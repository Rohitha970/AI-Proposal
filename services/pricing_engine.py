"""Authoritative pricing engine. Only exact IDs/rates in the CSV can be quoted."""
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def load_rate_card(path):
    rates={}
    with open(path,newline='',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            sid=(row.get('service_id') or '').strip()
            if not sid or sid in rates: raise ValueError('Rate card has a missing or duplicate service_id.')
            try: rate=Decimal(row['rate'])
            except (InvalidOperation,KeyError): raise ValueError(f'Invalid rate for {sid}.')
            if rate<0: raise ValueError(f'Negative rate is not allowed for {sid}.')
            rates[sid]={'service':row['service'].strip(),'unit':row['unit'].strip(),'rate':rate,'currency':row.get('currency','INR')}
    if not rates: raise ValueError('Rate card is empty.')
    return rates

def calculate_quote(line_items,rates):
    if not isinstance(line_items,list): raise ValueError('line_items must be a list.')
    lines=[]; subtotal=Decimal('0.00'); seen=set()
    for item in line_items:
        if not isinstance(item,dict): raise ValueError('Each quote line must be an object.')
        sid=str(item.get('service_id','')).strip()
        if sid not in rates: raise ValueError(f"Service '{sid}' is not in the approved rate card.")
        try: qty=Decimal(str(item.get('quantity',0)))
        except (InvalidOperation,ValueError): raise ValueError(f'Invalid quantity for {sid}.')
        if not qty.is_finite() or qty<0 or qty>10000: raise ValueError(f'Quantity out of allowed range for {sid}.')
        if qty.as_tuple().exponent < -2: raise ValueError(f'Quantity for {sid} supports at most two decimal places.')
        if sid in seen: raise ValueError(f'Duplicate service line {sid}; combine quantities into one line.')
        seen.add(sid); rate=rates[sid]['rate']; amount=(rate*qty).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP); subtotal+=amount
        lines.append({'service_id':sid,'service':rates[sid]['service'],'unit':rates[sid]['unit'],'quantity':float(qty),'rate':float(rate),'amount':float(amount),'calculation':f'{qty} × ₹{rate:,.2f} = ₹{amount:,.2f}','reason':str(item.get('reason',''))[:500]})
    subtotal=subtotal.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    return {'currency':'INR','lines':lines,'subtotal':float(subtotal),'tax':0.0,'total':float(subtotal),'tax_note':'Taxes, hosting and third-party charges are excluded unless separately listed in the approved rate card.'}
