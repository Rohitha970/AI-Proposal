"""Conservative English/Hindi/Hinglish rule-based proposal fallback.
All billable amounts are derived by the server from the approved CSV rate card.
"""
import re

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

def _has(text, patterns):
    return any(re.search(p, text, re.I) for p in patterns)

def _money(text):
    patterns = [
        r'(?:₹|rs\.?\s*|inr\s*)(\d[\d,]*(?:\.\d{1,2})?)',
        r'(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rupees?|rs\.?|inr)',
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            try: return float(m.group(1).replace(',', ''))
            except ValueError: pass
    return None

def _deadline(text):
    patterns = [
        (r'(?:within|in)\s+(\d{1,3})\s*(days?|weeks?|months?)', 'relative'),
        (r'(\d{1,3})\s*(days?|weeks?|months?)\s*(?:deadline|delivery|completion)?', 'relative'),
    ]
    for pattern, _ in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            n, unit = int(m.group(1)), m.group(2).lower()
            days = n * (7 if unit.startswith('week') else 30 if unit.startswith('month') else 1)
            return f"{n} {unit}", days
    return None, None

def _explicit_count(text, pattern):
    m = re.search(pattern, text, re.I)
    if not m: return None
    raw = m.group(1).lower()
    return int(raw) if raw.isdigit() else NUMBER_WORDS.get(raw)

def fallback_analyze(brief, rates=None):
    text = brief.strip(); low = text.lower()
    hindi = bool(re.search(r'[\u0900-\u097F]', text))
    hinglish = _has(low, [r'\bhume\b', r'\bmujhe\b', r'\bchahiye\b', r'\bbana(?:na)?\b', r'\bkarna hai\b'])
    language = 'Hindi' if hindi else ('Hinglish' if hinglish else 'English')

    if _has(low, [r'\bcrm\b', 'customer relationship', 'lead management', 'customer follow']):
        ptype, title, primary = 'CRM', 'CRM solution proposal', 'CRM_MODULE'
    elif _has(low, [r'\b(app|application)\b', 'android', 'ios', 'mobile', 'एप', 'मोबाइल']):
        ptype, title, primary = 'Mobile App', 'Mobile application proposal', 'APP_SCREEN'
    elif _has(low, ['seo', 'search engine', 'एसईओ']):
        ptype, title, primary = 'SEO', 'SEO services proposal', 'SEO_MONTH'
    elif _has(low, ['instagram', 'facebook', 'social media', 'social posts', 'reels', 'सोशल मीडिया']):
        ptype, title, primary = 'Social Media', 'Social media proposal', 'SOCIAL_POST'
    elif _has(low, ['google ads', 'meta ads', 'advertising', 'campaign', r'\bads\b']):
        ptype, title, primary = 'Digital Ads', 'Digital advertising proposal', 'ADS_CAMPAIGN'
    else:
        ptype, title, primary = 'Website', 'Website design and development proposal', 'WEB_LANDING'

    budget = _money(text)
    deadline_text, deadline_days = _deadline(text)
    page_count = _explicit_count(low, r'\b(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten)\s*[- ]?pages?\b')
    screen_count = _explicit_count(low, r'\b(\d{1,3})\s*(?:screens?|स्क्रीन)\b')
    module_count = _explicit_count(low, r'\b(\d{1,3})\s*modules?\b')
    post_count = _explicit_count(low, r'\b(\d{1,3})\s*posts?\b')
    campaign_count = _explicit_count(low, r'\b(\d{1,3})\s*campaigns?\b')
    month_count = _explicit_count(low, r'\b(\d{1,3})\s*months?\b')

    line_items = []
    def add(sid, qty, reason):
        if rates is None or sid in rates:
            line_items.append({'service_id': sid, 'quantity': qty if qty is not None else 0,
                               'reason': reason if qty is not None else 'Quantity not stated; awaiting client confirmation.'})

    if ptype == 'Website':
        if page_count:
            add('WEB_LANDING', 1, 'One base landing page within the explicitly stated total page count.')
            if page_count > 1: add('WEB_PAGE', page_count - 1, 'Additional pages derived from the explicitly stated total page count.')
        elif _has(low, [r'\blanding page\b', r'\bsingle[- ]page\b', r'\bone[- ]page\b']):
            add('WEB_LANDING', 1, 'One landing page explicitly requested.')
        else:
            add('WEB_LANDING', 0, 'Page count and base scope need confirmation.')
        integration_requested = _has(low, ['integration', 'whatsapp', 'razorpay', 'stripe', 'payment gateway', 'api'])
        if integration_requested:
            add('API_INTEGRATION', 0, 'Integration is requested, but the provider, API and data flow need confirmation.')
    elif ptype == 'Mobile App': add('APP_SCREEN', screen_count, 'Screen count explicitly stated.')
    elif ptype == 'CRM': add('CRM_MODULE', module_count, 'Module count explicitly stated.')
    elif ptype == 'SEO': add('SEO_MONTH', month_count, 'SEO duration explicitly stated.')
    elif ptype == 'Social Media':
        add('SOCIAL_POST', post_count, 'Post count explicitly stated.')
    elif ptype == 'Digital Ads': add('ADS_CAMPAIGN', campaign_count, 'Campaign count explicitly stated.')

    features = []
    feature_patterns = [
        (['home page', 'homepage'], 'Home page'), (['about us', 'about page'], 'About Us page'),
        (['menu'], 'Menu page/section'), (['gallery'], 'Gallery page/section'),
        (['contact page', 'contact details'], 'Contact page/details'),
        (['contact form', 'enquiry form', 'inquiry form'], 'Contact/enquiry form'),
        (['whatsapp'], 'WhatsApp contact/integration'), (['payment gateway', 'razorpay', 'stripe'], 'Online payment integration'),
        (['login', 'sign in', 'authentication'], 'User login/authentication'),
        (['admin dashboard', 'admin panel'], 'Admin dashboard/panel'),
        (['booking', 'appointment'], 'Booking/appointment workflow'),
        (['product catalog', 'products', 'ecommerce', 'e-commerce', 'online store'], 'Product catalogue/e-commerce functionality'),
        (['reports', 'analytics'], 'Reports/analytics'), (['attendance'], 'Attendance management'),
        (['fee record', 'fee payment'], 'Fee management'), (['instagram'], 'Instagram content/channel'),
        (['facebook'], 'Facebook content/channel'), (['google ads'], 'Google Ads campaign'),
        (['meta ads'], 'Meta Ads campaign'), (['keyword research'], 'Keyword research'),
    ]
    for terms, label in feature_patterns:
        if any(term in low for term in terms) and label not in features: features.append(label)
    if not features: features = ['Detailed feature list to be confirmed with the client.']

    missing, questions = [], []
    def ask(label, question): missing.append(label); questions.append(question)
    if budget is None: ask('budget', 'What is your approved budget or budget range?')
    if deadline_text is None: ask('deadline', 'What is your target launch date or delivery deadline?')
    if ptype == 'Website' and page_count is None and not _has(low, [r'\blanding page\b', r'\bsingle[- ]page\b', r'\bone[- ]page\b']):
        ask('page count', 'How many website pages are required?')
    if ptype == 'Mobile App' and screen_count is None: ask('screen count', 'Approximately how many app screens are required?')
    if ptype == 'CRM' and module_count is None: ask('module count', 'Which CRM modules are required?')
    if ptype == 'Social Media' and post_count is None: ask('post quantity', 'How many posts/reels are required per month or campaign?')
    if ptype == 'Digital Ads' and campaign_count is None: ask('campaign quantity', 'How many campaigns should be set up?')
    if ptype == 'SEO' and month_count is None: ask('SEO duration', 'For how many months is SEO support required?')
    if _has(low, ['whatsapp', 'razorpay', 'stripe', 'payment gateway', 'api', 'integration']) and not _has(low, ['whatsapp cloud api', 'twilio', 'razorpay', 'stripe', 'paypal', 'hubspot', 'salesforce', 'zoho']):
        ask('integration details', 'Which integration method/provider should be used, and what data should flow between systems?')
    if _has(low, ['login', 'admin', 'dashboard', 'portal', 'staff access', 'user roles', 'authentication']) and not _has(low, ['admin and staff', 'admin, staff', 'role-based', 'roles are']):
        ask('user roles', 'Which user roles need access, and what should each role be allowed to do?')
    if not questions: questions.append('Please confirm the acceptance criteria and final scope before approval.')

    if deadline_text:
        timeline = f"Target delivery: {deadline_text}. This is a client-stated target; milestone dates remain subject to scope approval and dependencies."
        milestones = [
            {'name':'Discovery and confirmation','duration':'First 15% of schedule','description':'Confirm requirements, page/screen counts, integrations and acceptance criteria.'},
            {'name':'Design and implementation','duration':'Next 65% of schedule','description':'Prepare and implement the approved scope; review progress against the target deadline.'},
            {'name':'Quality assurance and handover','duration':'Final 20% of schedule','description':'Test agreed workflows, resolve agreed defects and hand over the approved solution.'}
        ]
    else:
        timeline = 'To be confirmed after the client approves scope, dependencies and delivery target.'
        milestones = [
            {'name':'Discovery and confirmation','duration':'To be confirmed','description':'Confirm requirements, quantities, integrations and acceptance criteria.'},
            {'name':'Design and implementation','duration':'To be estimated after scope approval','description':'Prepare and implement the approved deliverables.'},
            {'name':'Quality assurance and handover','duration':'To be confirmed','description':'Test agreed workflows and hand over the approved solution.'}
        ]

    return {
        'project_title':title, 'project_type':ptype, 'client_summary':text[:800], 'language_detected':language,
        'requirements':[text], 'missing_information':missing, 'clarification_questions':questions,
        'budget_amount':budget, 'budget_currency':'INR' if budget is not None else None,
        'deadline_text':deadline_text, 'deadline_days':deadline_days,
        'deliverables':['Requirements and acceptance-criteria document','Approved solution design','Implementation of confirmed features','Testing and handover documentation'],
        'features':features, 'milestones':milestones, 'timeline':timeline,
        'out_of_scope':['Unlisted features or integrations','Third-party subscription and advertising spend','Content/data migration unless listed and priced','Ongoing maintenance and support after the agreed handover'],
        'assumptions':['All prices are taken only from the agency rate-card CSV.','Unconfirmed quantities remain zero and are excluded from the estimated subtotal.','Taxes, hosting and third-party fees are excluded unless explicitly added to the rate card.'],
        'line_items':line_items,
        'whatsapp_summary':'Thank you for sharing your requirement. We have prepared an initial scope and rate-card estimate. Please review the listed clarifications and confirm any zero-quantity items before approving the final scope, schedule and quotation.'
    }
