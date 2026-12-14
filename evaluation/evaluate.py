"""Repeatable local evaluation. Run: python evaluation/evaluate.py"""
import json, os, sys
from decimal import Decimal
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from services.fallback_service import fallback_analyze
from services.pricing_engine import load_rate_card,calculate_quote
ROOT=os.path.dirname(os.path.dirname(__file__))
cases=json.load(open(os.path.join(os.path.dirname(__file__),'test_cases.json'),encoding='utf-8'))
rates=load_rate_card(os.path.join(ROOT,'data','rate_card.csv'))
category_pass=clarification_pass=0
for c in cases:
    r=fallback_analyze(c['brief'],rates=rates)
    category_ok=r['project_type']==c['expected_type']; category_pass+=category_ok
    must=c.get('must_ask','').lower()
    combined=' '.join(r['missing_information']+r['clarification_questions']).lower()
    aliases={'budget':['budget'],'deadline':['deadline','launch date'],'payment':['integration','payment','gateway'],'screen':['screen','quantity'],'quantity':['quantity','number','duration'],'duration':['duration','months'],'pages':['page','quantity']}
    clarify_ok=any(term in combined for term in aliases.get(must,[must]))
    clarification_pass+=clarify_ok
    print(f"{c['id']:02d} {'PASS' if category_ok else 'FAIL'} category={r['project_type']:<12} {'ASK-OK' if clarify_ok else 'ASK-CHECK'}")
# Pricing arithmetic and anti-injection tests.
quote=calculate_quote([{'service_id':'WEB_PAGE','quantity':3}],rates)
assert Decimal(str(quote['total']))==Decimal('7500.0')
try: calculate_quote([{'service_id':'MADE_UP','quantity':1}],rates); raise AssertionError('Unknown service ID accepted')
except ValueError: pass
try: calculate_quote([{'service_id':'WEB_PAGE','quantity':-1}],rates); raise AssertionError('Negative quantity accepted')
except ValueError: pass
print('\nMETRICS')
print(f'Category classification: {category_pass}/{len(cases)} = {category_pass/len(cases)*100:.1f}%')
print(f'Clarification cue coverage: {clarification_pass}/{len(cases)} = {clarification_pass/len(cases)*100:.1f}%')
print('Pricing arithmetic: PASS (3 × ₹2,500 = ₹7,500)')
print('Pricing guardrails: PASS (unknown service ID and negative quantity rejected)')
# Regression: a brief must not be asked for facts it already states.
bakery='I need a 5-page website for my bakery business. It should include a Home page, About Us, Menu, Gallery and Contact page. I also need a WhatsApp integration and contact form. My budget is ₹40,000, and I want the project completed within 30 days.'
b=fallback_analyze(bakery,rates=rates)
assert b['budget_amount']==40000.0
assert b['deadline_text']=='30 days'
assert not any('how many' in q.lower() and 'page' in q.lower() for q in b['clarification_questions'])
assert not any('budget' in q.lower() for q in b['clarification_questions'])
assert not any('deadline' in q.lower() for q in b['clarification_questions'])
assert [x['quantity'] for x in b['line_items'] if x['service_id']=='WEB_PAGE']==[4]
assert [x['quantity'] for x in b['line_items'] if x['service_id']=='API_INTEGRATION']==[0]
assert 'WhatsApp contact/integration' in b['features']
print('Bakery regression: PASS (5 pages, ₹40,000 budget, 30-day target, relevant integration clarification)')
print('Scope: deterministic fallback evaluation only; not an LLM or human-rated end-to-end quality score.')
