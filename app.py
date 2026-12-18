import os, sqlite3, secrets, hmac, csv, io
from pathlib import Path
from datetime import date

def valid_date(value):
    try:
        parsed=date.fromisoformat(value)
        return parsed.isoformat() if parsed.isoformat()==value else ""
    except ValueError:
        return ""
from flask import Flask, g, render_template, request, redirect, url_for, flash, session, Response, abort
from werkzeug.security import generate_password_hash, check_password_hash

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, email TEXT, phone TEXT);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, sku TEXT UNIQUE NOT NULL, name TEXT NOT NULL, category TEXT NOT NULL, supplier_id INTEGER REFERENCES suppliers(id), stock INTEGER NOT NULL DEFAULT 0 CHECK(stock>=0), minimum INTEGER NOT NULL CHECK(minimum>=0), target INTEGER NOT NULL CHECK(target>=minimum), cost INTEGER NOT NULL CHECK(cost>=0));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), supplier_id INTEGER NOT NULL REFERENCES suppliers(id), quantity INTEGER NOT NULL CHECK(quantity>0), cost INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Received','Cancelled')), created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL, reason TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
'''

def csv_download(filename, headers, records):
    def safe(value):
        if isinstance(value, str) and (value.startswith(('\t', '\r', '\n')) or value.lstrip().startswith(('=', '+', '-', '@'))):
            return "'" + value
        return value
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(headers)
    for record in records:
        writer.writerow([safe(value) for value in record])
    return Response(stream.getvalue(), mimetype='text/csv', headers={
        'Content-Disposition': f'attachment; filename={filename}.csv',
        'Cache-Control': 'no-store',
    })


def suppliers_csv(items):
    return csv_download('suppliers', ['Name', 'Email', 'Phone', 'Product count'],
                        ([p['name'],p['email'],p['phone'],p['product_count']] for p in items))


def movements_csv(items):
    return csv_download('movements', ['SKU', 'Product', 'Quantity', 'Reason', 'Created UTC'],
                        ([p['sku'],p['name'],p['quantity'],p['reason'],p['created']] for p in items))


def movement_summary_csv(items):
    return csv_download(
        'movement_summary',
        ['SKU', 'Product', 'Stock In', 'Stock Out', 'Net Movement', 'Movement Count'],
        ([p['sku'],p['name'],p['inbound'],p['outbound'],p['net'],p['movement_count']]
         for p in items)
    )


def daily_movement_summary_csv(items):
    return csv_download(
        'daily_movement_summary',
        ['Date UTC', 'Stock In', 'Stock Out', 'Net Movement', 'Movement Count'],
        ([p['movement_date'],p['inbound'],p['outbound'],p['net'],p['movement_count']]
         for p in items)
    )



def monthly_movement_summary_csv(items):
    return csv_download(
        'monthly_movement_summary',
        ['Month UTC', 'Stock In', 'Stock Out', 'Net Movement', 'Movement Count'],
        ([p['movement_month'],p['inbound'],p['outbound'],p['net'],p['movement_count']]
         for p in items)
    )


def orders_csv(items):
    return csv_download('orders', ['ID', 'Product', 'Supplier', 'Quantity', 'Unit cost (INR)', 'Status', 'Created UTC'],
                        ([p['id'],p['name'],p['supplier'],p['quantity'],f"{p['cost']/100:.2f}",p['status'],p['created']] for p in items))


def reorder_csv(items):
    return csv_download('reorder', ['SKU', 'Product', 'Supplier', 'Stock', 'Incoming', 'Suggested', 'Estimated cost (INR)'],
                        ([p['sku'],p['name'],p['supplier'],p['stock'],p['incoming'],p['suggested'],f"{p['suggested']*p['cost']/100:.2f}"] for p in items))


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(exist_ok=True)
    keyfile = Path(app.instance_path)/'secret.key'
    if not keyfile.exists():
        keyfile.write_text(secrets.token_hex(32))
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or keyfile.read_text(), DATABASE=str(Path(app.instance_path)/'inventory.db'), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    if config: app.config.update(config)

    def db():
        if 'db' not in g:
            g.db=sqlite3.connect(app.config['DATABASE'], timeout=10)
            g.db.row_factory=sqlite3.Row
            g.db.execute('PRAGMA foreign_keys=ON')
        return g.db

    @app.teardown_appcontext
    def close(error):
        conn=g.pop('db',None)
        if conn: conn.close()

    with app.app_context():
        db().executescript(SCHEMA)
        db().commit()

    @app.before_request
    def guard():
        if 'csrf' not in session: session['csrf']=secrets.token_hex(32)
        if request.method=='POST' and not hmac.compare_digest(session['csrf'],request.form.get('csrf','')): abort(400)
        if request.endpoint not in ('landing','login','setup','static') and not session.get('user'): return redirect(url_for('login'))

    @app.context_processor
    def globals_():
        return dict(csrf=session.get('csrf'), money=lambda cents: f'₹{cents/100:,.2f}')

    def rows(sql, args=()): return db().execute(sql,args).fetchall()
    def number(name, minimum=0):
        value=int(request.form[name])
        if not minimum<=value<=100000000: raise ValueError('Invalid '+name)
        return value
    def required(name):
        value=request.form.get(name,'').strip()
        if not value or len(value)>200: raise ValueError('Invalid '+name)
        return value
    def change_stock(pid, delta, reason):
        result=db().execute('UPDATE products SET stock=stock+? WHERE id=? AND stock+?>=0',(delta,pid,delta))
        if result.rowcount!=1: raise ValueError('Product not found or insufficient stock')
        db().execute('INSERT INTO movements(product_id,quantity,reason) VALUES(?,?,?)',(pid,delta,reason))
    def submit(action, endpoint):
        try:
            with db():
                db().execute('BEGIN IMMEDIATE')
                action()
            flash('Changes saved successfully.','success')
        except (ValueError, KeyError, sqlite3.IntegrityError) as exc:
            flash(str(exc),'error')
        return redirect(url_for(endpoint))

    @app.route('/setup', methods=['GET','POST'])
    def setup():
        if rows('SELECT id FROM users LIMIT 1'): return redirect(url_for('login'))
        if request.method=='POST':
            def action():
                if rows('SELECT id FROM users LIMIT 1'): raise ValueError('Already configured')
                password=request.form.get('password','')
                if len(password)<10: raise ValueError('Use at least 10 characters')
                db().execute('INSERT INTO users(username,password) VALUES(?,?)',(required('username'),generate_password_hash(password)))
            return submit(action,'setup')
        return render_template('auth.html',setup=True)

    @app.route('/login',methods=['GET','POST'])
    def login():
        if not rows('SELECT id FROM users LIMIT 1'): return redirect(url_for('setup'))
        if request.method=='POST':
            user=db().execute('SELECT * FROM users WHERE username=?',(request.form.get('username'),)).fetchone()
            if user and check_password_hash(user['password'],request.form.get('password','')):
                session.clear(); session['user']=user['username']; return redirect(url_for('dashboard'))
            flash('Invalid username or password','error')
        return render_template('auth.html',setup=False)

    @app.post('/logout')
    def logout():
        session.clear(); return redirect(url_for('login'))

    inventory_sql='''SELECT p.*,s.name supplier,COALESCE((SELECT SUM(quantity) FROM orders WHERE product_id=p.id AND status='Pending'),0) incoming FROM products p LEFT JOIN suppliers s ON s.id=p.supplier_id'''
    def inventory(): return rows(inventory_sql+' ORDER BY p.name')
    def recommendations():
        items = [
            dict(p, suggested=max(0, p['target'] - p['stock'] - p['incoming']))
            for p in inventory()
            if p['stock'] <= p['minimum']
        ]
        return sorted(items, key=lambda p: (p['stock'], p['name'].casefold()))

    @app.get('/home')
    def landing():
        return render_template('landing.html')

    @app.get('/')
    @app.get('/dashboard')
    def dashboard():
        products=inventory()
        categories={}
        for p in products:
            group=categories.setdefault(p['category'],{'units':0,'value':0,'products':0})
            group['units']+=p['stock']; group['value']+=p['stock']*p['cost']; group['products']+=1
        total_inventory_value=sum(p['stock']*p['cost'] for p in products)
        for group in categories.values():
            group['value_percentage']=round(group['value']*100/total_inventory_value) if total_inventory_value else 0
        supplier_summary={}
        for p in products:
            name=p['supplier'] or 'Unassigned'
            group=supplier_summary.setdefault(name,{'products':0,'units':0,'value':0})
            group['products']+=1
            group['units']+=p['stock']
            group['value']+=p['stock']*p['cost']
        for group in supplier_summary.values():
            group['value_percentage']=round(group['value']*100/total_inventory_value) if total_inventory_value else 0
        supplier_summary=sorted(supplier_summary.items())
        incoming_value=sum(p['incoming'] for p in products)
        product_count=len(products)
        healthy_count=sum(p['stock']>p['minimum'] for p in products)
        low_stock_count=sum(0<p['stock']<=p['minimum'] for p in products)
        out_of_stock=sum(p['stock']==0 for p in products)
        healthy_percentage=round(healthy_count*100/product_count) if product_count else 0
        low_stock_percentage=round(low_stock_count*100/product_count) if product_count else 0
        out_of_stock_percentage=round(out_of_stock*100/product_count) if product_count else 0
        return render_template('dashboard.html',products=products,categories=sorted(categories.items()),supplier_summary=supplier_summary,incoming_units=incoming_value,out_of_stock=out_of_stock,healthy_count=healthy_count,low_stock_count=low_stock_count,low_stock_percentage=low_stock_percentage,out_of_stock_percentage=out_of_stock_percentage,healthy_percentage=healthy_percentage,healthy_status='Excellent' if healthy_percentage>=90 else 'Good' if healthy_percentage>=70 else 'Needs Attention',low=recommendations(),total=sum(p['stock'] for p in products),value=sum(p['stock']*p['cost'] for p in products),pending=rows("SELECT COUNT(*) n FROM orders WHERE status='Pending'")[0]['n'])

    @app.route('/products',methods=['GET','POST'])
    def products():
        if request.method=='POST':
            def action():
                pid=request.form.get('id'); minimum=number('minimum'); target=number('target')
                if target<minimum: raise ValueError('Target must be at least minimum')
                values=(required('sku'),required('name'),required('category'),request.form.get('supplier_id') or None,minimum,target,number('cost'))
                if pid:
                    result=db().execute('UPDATE products SET sku=?,name=?,category=?,supplier_id=?,minimum=?,target=?,cost=? WHERE id=?',(*values,pid))
                    if result.rowcount!=1: raise ValueError('Product not found')
                else:
                    cur=db().execute('INSERT INTO products(sku,name,category,supplier_id,minimum,target,cost) VALUES(?,?,?,?,?,?,?)',values)
                    opening=number('stock')
                    if opening: change_stock(cur.lastrowid,opening,'Opening stock')
            return submit(action,'products')
        q=request.args.get('q','').strip().lower()
        catalog=inventory()
        items=[p for p in catalog if q in (p['name']+' '+p['sku']+' '+p['category']).lower()]
        category=request.args.get('category','')
        if category: items=[p for p in items if p['category']==category]
        availability=request.args.get('availability','')
        if availability=='low': items=[p for p in items if 0<p['stock']<=p['minimum']]
        elif availability=='empty': items=[p for p in items if p['stock']==0]
        elif availability=='healthy': items=[p for p in items if p['stock']>p['minimum']]
        sort=request.args.get("sort", "name")
        if sort=="stock": items.sort(key=lambda p:(p["stock"],p["name"].casefold()))
        elif sort=="stock-desc": items.sort(key=lambda p:(-p["stock"],p["name"].casefold()))
        elif sort=="value": items.sort(key=lambda p:(-p["stock"]*p["cost"],p["name"].casefold()))
        categories=sorted({p['category'] for p in catalog}, key=str.casefold)
        edit=next((p for p in inventory() if str(p['id'])==request.args.get('edit')),None)
        if request.args.get('format') == 'csv':
            return csv_download('catalog', ['SKU', 'Name', 'Category', 'Supplier', 'Stock', 'Minimum', 'Target', 'Incoming', 'Unit cost (INR)'], ([p['sku'],p['name'],p['category'],p['supplier'],p['stock'],p['minimum'],p['target'],p['incoming'],f"{p['cost']/100:.2f}"] for p in items))
        return render_template('products.html',items=items,suppliers=rows('SELECT * FROM suppliers ORDER BY name'),edit=edit,q=q,sort=sort,category=category,categories=categories,availability=availability,visible_value=sum(p['stock']*p['cost'] for p in items),visible_units=sum(p['stock'] for p in items),in_stock_count=sum(1 for p in catalog if p['stock']>p['minimum']),low_stock_count=sum(1 for p in catalog if 0<p['stock']<=p['minimum']),out_of_stock_count=sum(1 for p in catalog if p['stock']==0))

    @app.route('/suppliers',methods=['GET','POST'])
    def suppliers():
        if request.method=='POST':
            def action():
                email=request.form.get('email','').strip()
                phone=request.form.get('phone','').strip()
                if len(email)>254 or len(phone)>50: raise ValueError('Contact details are too long')
                values=(required('name'),email,phone)
                if request.form.get('id'):
                    result=db().execute('UPDATE suppliers SET name=?,email=?,phone=? WHERE id=?',(*values,request.form['id']))
                    if result.rowcount!=1: raise ValueError('Supplier not found')
                else: db().execute('INSERT INTO suppliers(name,email,phone) VALUES(?,?,?)',values)
            return submit(action,'suppliers')
        q=request.args.get('q','').strip()
        items=rows('SELECT s.*, (SELECT COUNT(*) FROM products p WHERE p.supplier_id=s.id) product_count FROM suppliers s ORDER BY s.name')
        assignment=request.args.get("assignment", "")
        if assignment=="assigned": items=[s for s in items if s["product_count"]>0]
        elif assignment=="empty": items=[s for s in items if s["product_count"]==0]
        if q: items=[s for s in items if q.casefold() in ' '.join(s[k] or '' for k in ('name','email','phone')).casefold()]
        if request.args.get('format') == 'csv':
            return suppliers_csv(items)
        return render_template('suppliers.html',items=items,q=q,assignment=assignment)

    @app.route('/stock',methods=['GET','POST'])
    def stock():
        if request.method=='POST':
            def action():
                qty=number('quantity',1)
                direction=request.form.get('direction')
                if direction not in ('in','out'): raise ValueError('Invalid movement')
                change_stock(number('product_id',1),qty if direction=='in' else -qty,required('reason'))
            return submit(action,'stock')
        selected=request.args.get('product','')
        sql='SELECT m.*,p.name,p.sku FROM movements m JOIN products p ON p.id=m.product_id'
        conditions=[]; args=[]
        if selected.isascii() and selected.isdecimal() and len(selected)<=10:
            conditions.append('m.product_id=?'); args.append(int(selected))
        direction=request.args.get('direction','')
        if direction=='in': conditions.append('m.quantity>0')
        elif direction=='out': conditions.append('m.quantity<0')
        reason=request.args.get('reason','').strip()
        if reason:
            conditions.append('instr(lower(m.reason), lower(?))>0'); args.append(reason)
        start=valid_date(request.args.get("start", ""))
        end=valid_date(request.args.get("end", ""))
        if start: conditions.append("date(m.created)>=?"); args.append(start)
        if end: conditions.append("date(m.created)<=?"); args.append(end)
        items=rows(sql+(' WHERE '+' AND '.join(conditions) if conditions else '')+' ORDER BY m.id DESC',args)
        if request.args.get('format') == 'csv':
            return movements_csv(items)
        where=' WHERE '+' AND '.join(conditions) if conditions else ''
        movement_summary=rows(
            'SELECT p.id,p.name,p.sku,'
            'SUM(CASE WHEN m.quantity>0 THEN m.quantity ELSE 0 END) inbound,'
            'SUM(CASE WHEN m.quantity<0 THEN -m.quantity ELSE 0 END) outbound,'
            'SUM(m.quantity) net,COUNT(*) movement_count '
            'FROM movements m JOIN products p ON p.id=m.product_id'
            +where+' GROUP BY p.id,p.name,p.sku ORDER BY p.name',
            args
        )
        if request.args.get('format') == 'summary_csv':
            return movement_summary_csv(movement_summary)
        movement_totals={
            'inbound':sum(m['inbound'] for m in movement_summary),
            'outbound':sum(m['outbound'] for m in movement_summary),
            'net':sum(m['net'] for m in movement_summary),
            'count':sum(m['movement_count'] for m in movement_summary)
        }
        daily_movement_summary=rows(
            'SELECT date(m.created) movement_date,'
            'SUM(CASE WHEN m.quantity>0 THEN m.quantity ELSE 0 END) inbound,'
            'SUM(CASE WHEN m.quantity<0 THEN -m.quantity ELSE 0 END) outbound,'
            'SUM(m.quantity) net,COUNT(*) movement_count '
            'FROM movements m JOIN products p ON p.id=m.product_id'
            +where+' GROUP BY date(m.created) ORDER BY date(m.created) DESC',
            args
        )
        if request.args.get('format') == 'daily_summary_csv':
            return daily_movement_summary_csv(daily_movement_summary)
        monthly_movement_summary=rows(
            "SELECT strftime('%Y-%m',m.created) movement_month,"
            'SUM(CASE WHEN m.quantity>0 THEN m.quantity ELSE 0 END) inbound,'
            'SUM(CASE WHEN m.quantity<0 THEN -m.quantity ELSE 0 END) outbound,'
            'SUM(m.quantity) net,COUNT(*) movement_count '
            'FROM movements m JOIN products p ON p.id=m.product_id'
            +where+' GROUP BY strftime("%Y-%m",m.created) '
            'ORDER BY strftime("%Y-%m",m.created) DESC',
            args
        )
        if request.args.get('format') == 'monthly_summary_csv':
            return monthly_movement_summary_csv(monthly_movement_summary)
        monthly_movement_comparison=[]
        for index,month in enumerate(monthly_movement_summary):
            previous=(
                monthly_movement_summary[index+1]
                if index+1<len(monthly_movement_summary) else None
            )

            def percentage_change(current,prior):
                if prior == 0:
                    return 100.0 if current > 0 else 0.0
                return round((current-prior)*100/prior,1)

            monthly_movement_comparison.append({
                'movement_month':month['movement_month'],
                'inbound_change':(
                    percentage_change(month['inbound'],previous['inbound'])
                    if previous else None
                ),
                'outbound_change':(
                    percentage_change(month['outbound'],previous['outbound'])
                    if previous else None
                ),
                'net_difference':(
                    month['net']-previous['net'] if previous else None
                )
            })
        return render_template('stock.html',products=inventory(),items=items,movement_summary=movement_summary,movement_totals=movement_totals,daily_movement_summary=daily_movement_summary,monthly_movement_summary=monthly_movement_summary,monthly_movement_comparison=monthly_movement_comparison,selected=selected,direction=direction,reason=reason,start=start,end=end,inbound=sum(m['quantity'] for m in items if m['quantity']>0),outbound=-sum(m['quantity'] for m in items if m['quantity']<0))

    @app.get('/reorder')
    def reorder():
        items=recommendations()
        scope=request.args.get('scope','')
        if scope=='actionable': items=[p for p in items if p['suggested'] and p['supplier_id']]
        elif scope=='unassigned': items=[p for p in items if not p['supplier_id']]
        elif scope=='covered': items=[p for p in items if not p['suggested']]
        priority=request.args.get("priority", "")
        if priority=="shortage": items.sort(key=lambda p:(-(p["minimum"]-p["stock"]),p["name"].casefold()))
        elif priority=="cost": items.sort(key=lambda p:(-p["suggested"]*p["cost"],p["name"].casefold()))
        if request.args.get('format') == 'csv':
            return reorder_csv(items)
        return render_template('reorder.html',items=items,scope=scope,priority=priority,planned_cost=sum(p['suggested']*p['cost'] for p in items if p['supplier_id']))

    @app.route('/orders',methods=['GET','POST'])
    def orders():
        if request.method=='POST':
            def action():
                pid=number('product_id',1); qty=number('quantity',1)
                p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
                if not p or not p['supplier_id']: raise ValueError('Assign a supplier first')
                if request.form.get('smart')=='1':
                    rec=next((r for r in recommendations() if r['id']==pid),None)
                    if not rec or not rec['suggested']: raise ValueError('No reorder needed')
                    qty=rec['suggested']
                db().execute('INSERT INTO orders(product_id,supplier_id,quantity,cost) VALUES(?,?,?,?)',(pid,p['supplier_id'],qty,p['cost']))
            return submit(action,'orders')
        status=request.args.get('status','')
        sql='SELECT o.*,p.name,s.name supplier FROM orders o JOIN products p ON p.id=o.product_id JOIN suppliers s ON s.id=o.supplier_id'
        conditions=[]; args=[]
        if status in ('Pending','Received','Cancelled'):
            conditions.append('o.status=?'); args.append(status)
        q=request.args.get('q','').strip()
        if q:
            conditions.append('(instr(lower(p.name),lower(?))>0 OR instr(lower(s.name),lower(?))>0)'); args.extend([q,q])
        start=valid_date(request.args.get("start", ""))
        end=valid_date(request.args.get("end", ""))
        if start: conditions.append("date(o.created)>=?"); args.append(start)
        if end: conditions.append("date(o.created)<=?"); args.append(end)
        items=rows(sql+(' WHERE '+' AND '.join(conditions) if conditions else '')+' ORDER BY o.id DESC',args)
        order_value=sum(o['quantity']*o['cost'] for o in items)
        if request.args.get('format') == 'csv':
            return orders_csv(items)
        return render_template('orders.html',products=inventory(),items=items,status=status,order_value=order_value,q=q,start=start,end=end,order_units=sum(o['quantity'] for o in items))

    @app.post('/orders/<int:oid>/<status>')
    def order_status(oid,status):
        def action():
            if status not in ('Received','Cancelled'): raise ValueError('Invalid status')
            order=db().execute('SELECT * FROM orders WHERE id=? AND status=\'Pending\'',(oid,)).fetchone()
            if not order: raise ValueError('Order already closed or missing')
            if status=='Received': change_stock(order['product_id'],order['quantity'],f'Purchase order #{oid}')
            db().execute('UPDATE orders SET status=? WHERE id=?',(status,oid))
        return submit(action,'orders')

    @app.route('/operations', methods=['GET','POST'])
    def operations():
        from inventory_tools.bulk import import_catalog, apply_counts
        if request.method=='POST':
            def action():
                content=request.form.get('csv','')
                operation=request.form.get('operation')
                if operation=='catalog': import_catalog(db(),content)
                elif operation=='count': apply_counts(db(),content)
                else: raise ValueError('Invalid operation')
            return submit(action,'operations')
        return render_template('operations.html')

    @app.get('/planning')
    def planning():
        from inventory_tools.planning import allocate_budget
        budget=request.args.get('budget',100000,type=int)
        pack=request.args.get('pack',1,type=int)
        if not 0<=budget<=100000000000 or not 1<=pack<=100000:
            flash('Invalid budget or pack size','error')
            budget,pack=100000,1
        try:
            items,remaining=allocate_budget(inventory(),budget,pack)
        except ValueError as exc:
            flash(str(exc),'error')
            items,remaining=[],budget
        return render_template('planning.html',items=items,budget=budget,pack=pack,remaining=remaining)

    @app.post('/planning/create')
    def create_planned_orders():
        from inventory_tools.planning import create_budget_orders
        def action():
            try:
                budget=int(request.form.get('budget',''))
                pack=int(request.form.get('pack',''))
            except ValueError as exc:
                raise ValueError('Invalid budget or pack size') from exc
            if not 0<=budget<=100000000000 or not 1<=pack<=100000:
                raise ValueError('Invalid budget or pack size')
            created,_=create_budget_orders(db(),inventory(),budget,pack)
            if not created: raise ValueError('No eligible purchase orders')
        return submit(action,'orders')

    @app.get('/insights')
    def insights():
        from inventory_tools.insights import ledger,demand,procurement
        days=request.args.get('days',30,type=int)
        if days not in (7,30,90): days=30
        return render_template('insights.html',ledger=ledger(db()),demand=demand(db(),days),suppliers=procurement(db()),days=days)

    @app.get('/export')
    def export():
        stream=io.StringIO(); writer=csv.writer(stream); writer.writerow(['SKU','Name','Category','Stock','Minimum','Target','Incoming','Unit cost (INR)'])
        def safe(value): return "'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')) else value
        for p in inventory(): writer.writerow([safe(p[k]) for k in ('sku','name','category','stock','minimum','target','incoming')]+[p['cost']/100])
        return Response(stream.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=inventory.csv'})
    return app

if __name__=='__main__':
    create_app().run(host='127.0.0.1',port=5000)
