"""AI orchestration with strict validation and deterministic fallback."""
import json, os, re, logging
from dotenv import load_dotenv
from .fallback_service import fallback_analyze

load_dotenv()
log = logging.getLogger(__name__)
SYSTEM_PROMPT = '''You are a cautious digital-agency proposal analyst. Analyze the client brief in English, Hindi or Hinglish. Never invent client facts, prices, budgets, deadlines, quantities, integrations or page/screen counts. Explicitly identify missing information and ask concise questions. A numeric quantity may be used only if explicitly stated or unambiguously implied by the brief; otherwise quantity MUST be 0 and explain confirmation is needed. Do not estimate a delivery timeline; use "To be confirmed" unless the client gave a deadline and the work duration is supported. Select line_items only from the supplied rate-card IDs. Do not calculate rates or totals. Return only valid JSON with keys: project_title, project_type (Website|Mobile App|CRM|SEO|Social Media|Digital Ads|Other), client_summary, language_detected (English|Hindi|Hinglish|Other), requirements[], missing_information[], clarification_questions[], deliverables[], features[], milestones[{name,duration,description}], timeline, out_of_scope[], assumptions[], line_items[{service_id,quantity,reason}], whatsapp_summary. Keep the client's original language in summary/questions where appropriate.'''

def _json(text):
    text = (text or '').strip()
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I)
    a, b = text.find('{'), text.rfind('}')
    if a < 0 or b < a: raise ValueError('AI response did not contain JSON')
    return json.loads(text[a:b+1])

def _normalize(data, brief, allowed_ids):
    if not isinstance(data, dict): raise ValueError('AI response must be an object')
    list_fields = ['requirements','missing_information','clarification_questions','deliverables','features','milestones','out_of_scope','assumptions','line_items']
    for k in list_fields:
        if not isinstance(data.get(k), list): data[k] = []
    data.setdefault('project_title','Project proposal')
    data.setdefault('project_type','Other')
    data.setdefault('client_summary',brief[:500])
    data.setdefault('language_detected','Other')
    data.setdefault('timeline','To be confirmed')
    data.setdefault('whatsapp_summary','Thank you for sharing your requirement. Please confirm the open questions so we can finalize the scope and quotation.')
    safe_items=[]
    for item in data['line_items']:
        if not isinstance(item,dict): continue
        sid=str(item.get('service_id',''))
        if sid not in allowed_ids: continue
        try: qty=float(item.get('quantity',0))
        except (TypeError,ValueError): qty=0
        if qty < 0 or qty > 10000: qty=0
        # Guard against model-invented quantities: require a matching explicit count in the brief.
        patterns={
            'WEB_LANDING':r'(?:\b1\s*(?:landing|home)?\s*page\b|\blanding page\b|\bsingle page\b|\bone[- ]page\b|\b\d+\s*[- ]?pages?\b)',
            'WEB_PAGE':r'\b\d+\s*[- ]?\s*pages?\b',
            'APP_SCREEN':r'\b\d+\s*(?:screens?|स्क्रीन)\b',
            'CRM_MODULE':r'\b\d+\s*modules?\b',
            'SEO_MONTH':r'\b\d+\s*months?\b',
            'SOCIAL_POST':r'\b\d+\s*posts?\b',
            'ADS_CAMPAIGN':r'\b\d+\s*campaigns?\b',
            'API_INTEGRATION':r'\b\d+\s*integrations?\b',
            'QA_HOUR':r'\b\d+\s*(?:qa|testing) hours?\b'
        }
        if qty>0 and sid in patterns and not re.search(patterns[sid],brief,re.I): qty=0
        safe_items.append({'service_id':sid,'quantity':qty,'reason':str(item.get('reason',''))[:300]})
    data['line_items']=safe_items
    if any(float(x.get('quantity',0))==0 for x in safe_items):
        data['missing_information'].append('billable quantity confirmation')
        data['clarification_questions'].append('Please confirm the exact quantity for each unpriced service line before we finalize the quotation.')
    data['milestones']=[m for m in data['milestones'] if isinstance(m,dict)][:8]
    for k in ['requirements','missing_information','clarification_questions','deliverables','features','out_of_scope','assumptions']:
        data[k]=[str(x)[:500] for x in data[k][:20]]
    return data

def analyze_brief(brief, rates=None):
    load_dotenv(override=False)
    allowed_ids=set((rates or {}).keys())
    api_key=os.getenv('GEMINI_API_KEY','').strip()
    if api_key:
        try:
            from google import genai
            from google.genai import types
            catalog=[{'service_id':k,'service':v['service'],'unit':v['unit']} for k,v in (rates or {}).items()]
            client=genai.Client(api_key=api_key)
            model=os.getenv('GEMINI_MODEL','gemini-2.5-flash').strip()
            response=client.models.generate_content(model=model,contents=f'Approved rate-card service IDs (do not create prices):\n{json.dumps(catalog,ensure_ascii=False)}\n\nClient brief:\n{brief}',config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT,response_mime_type='application/json',temperature=0.1,max_output_tokens=3500))
            result=_normalize(_json(response.text),brief,allowed_ids)
            # Preserve high-confidence facts extracted deterministically from the original brief.
            facts=fallback_analyze(brief, rates=rates)
            result['budget_amount']=facts.get('budget_amount')
            result['budget_currency']=facts.get('budget_currency')
            result['deadline_text']=facts.get('deadline_text')
            result['deadline_days']=facts.get('deadline_days')
            if facts.get('features'):
                result['features']=list(dict.fromkeys(facts['features'] + result.get('features', [])))[:20]
            # Remove clarification questions for facts already explicitly supplied by the client.
            known_labels=[]
            if facts.get('budget_amount') is not None: known_labels.append('budget')
            if facts.get('deadline_text'): known_labels.append('deadline')
            if re.search(r'\b\d+\s*[- ]?pages?\b', brief, re.I): known_labels.append('page')
            if known_labels:
                patterns={'budget':r'budget', 'deadline':r'deadline|launch date|delivery date', 'page':r'how many.*pages?'}
                result['clarification_questions']=[q for q in result.get('clarification_questions', []) if not any(re.search(patterns[k], q, re.I) for k in known_labels)]
                result['missing_information']=[x for x in result.get('missing_information', []) if not any(k in str(x).lower() for k in known_labels)]
            # Deterministic checks add genuinely missing details the model may have omitted.
            result['missing_information']=list(dict.fromkeys(result.get('missing_information', []) + facts.get('missing_information', [])))
            result['clarification_questions']=list(dict.fromkeys(result.get('clarification_questions', []) + facts.get('clarification_questions', [])))
            result['_ai_used']=True
            result['_ai_status']='Gemini response validated'
            return result
        except Exception as exc:
            log.exception('Gemini unavailable; using local fallback')
            result=fallback_analyze(brief, rates=rates)
            result['_ai_used']=False
            result['_ai_status']=f'Gemini unavailable; local fallback used ({type(exc).__name__})'
            return result
    result=fallback_analyze(brief, rates=rates)
    result['_ai_used']=False
    result['_ai_status']='No API key configured; local fallback used'
    return result
