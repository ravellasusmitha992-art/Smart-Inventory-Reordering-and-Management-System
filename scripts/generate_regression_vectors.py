from itertools import product
from pathlib import Path
from decimal import Decimal, ROUND_CEILING

root=Path('tests/scenarios')
def emit(name, cases):
    lines=['"""Explicit regression vectors for inventory boundary conditions."""','CASES = [']
    for case in cases:
        lines.append('    {')
        for key,value in case.items():
            lines.append(f'        {key!r}: {value!r},')
        lines.append('    },')
    lines.append(']')
    (root/f'{name}.py').write_text('\n'.join(lines)+'\n')
    print(name,len(cases),len(lines))

planning=[]
for (minimum,target), stock,incoming,pack,cost in product(
        [(0,0),(0,12),(3,8),(5,20),(10,40)],
        [0,1,3,5,10,21], [0,1,5,12,40], [1,5,12], [0,199]):
    gap=target-stock-incoming
    quantity=0 if stock>minimum or gap<=0 else int((Decimal(gap)/pack).to_integral_value(rounding=ROUND_CEILING))*pack
    reason='Healthy' if stock>minimum else 'Covered' if gap<=0 else 'Critical' if not stock else 'Low stock'
    planning.append(dict(stock=stock,incoming=incoming,minimum=minimum,target=target,pack=pack,cost=cost,
                         expected_quantity=quantity,expected_total=quantity*cost,
                         expected_projected=stock+incoming+quantity,expected_reason=reason))
emit('planning_vectors',planning)

budget_cases=[]
for stock, target, incoming, pack, budget, price, assigned in product(
        [0,2,4],[5,12,25],[0,3,12],[1,4,6],[0,500,2500],[0,125],[False,True]):
    minimum=3
    gap=target-stock-incoming
    suggested=0 if stock>minimum or gap<=0 else int((Decimal(gap)/pack).to_integral_value(rounding=ROUND_CEILING))*pack
    # Independent oracle enumerates all feasible pack counts, rather than using allocator formula.
    feasible=(n for n in range(0,suggested+1,pack) if n*price<=budget)
    allocated=max(feasible) if assigned else 0
    budget_cases.append(dict(stock=stock,target=target,incoming=incoming,pack=pack,budget=budget,price=price,
                             supplier=assigned,expected_suggestion=suggested,expected_allocation=allocated,
                             expected_spend=allocated*price,expected_remaining=budget-allocated*price,
                             expected_gap=max(0,gap-allocated)))
emit('budget_vectors',budget_cases)

counts=[]
for recorded,counted,cost in product([0,1,2,9,10,100,10000],[0,1,2,9,10,100,10000],[0,1,99,10000]):
    counts.append(dict(recorded=recorded,counted=counted,cost=cost,
                       expected_delta=counted-recorded,expected_absolute=max(recorded,counted)-min(recorded,counted),
                       expected_value=(counted-recorded)*cost,expected_direction='Gain' if counted>recorded else 'Loss' if counted<recorded else 'Match'))
emit('count_vectors',counts)
