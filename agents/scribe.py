"""Scribe agent — profiles businesses from lead data using LLM."""
from lib.supabase import get_supabase
from lib.llm import call_llm, parse_json_response

SYSTEM_PROMPT = """You are Scribe, a business intelligence agent for a Nigerian web agency.
Given a business lead, produce a factual business profile.

Return ONLY a JSON object (no markdown, no explanation):
{
  "business_summary": "2-3 factual sentences about the business",
  "target_audience": "who their customers actually are",
  "estimated_size": "small|medium|large",
  "website_pitch": "WHY this specific business needs a website — be specific, reference their category, location, reviews",
  "recommended_pages": ["home", "about", "contact"],
  "color_notes": "observed or suggested brand colors (hex if possible)",
  "tone_notes": "suggested tone: professional, casual, luxurious, friendly, etc.",
  "price_recommendation_ngn": 150000
}

Rules:
- NEVER invent facts. If unknown, use "Unknown".
- Price: 1-2 pages = 80000-150000, 3-4 pages = 150000-300000, 5+ pages = 300000-600000
- recommended_pages must be from: home, about, contact, menu, services, gallery, booking, testimonials, faq, blog, order, portfolio
- Be SPECIFIC in the pitch — not "you need a website" but WHY this business needs one
- Return ONLY valid JSON"""


async def run_scribe(lead_id: str) -> dict:
    """Profile a business lead and save to business_profiles table."""
    sb = get_supabase()

    # 1. Load lead
    resp = sb.table("leads").select("*").eq("id", lead_id).execute()
    if not resp.data:
        raise ValueError(f"Lead {lead_id} not found")
    lead = resp.data[0]

    # 2. Build context for LLM
    user_prompt = f"""Profile this Nigerian business:

Business Name: {lead['business_name']}
Category: {lead['category']}
City: {lead['city']}
Area: {lead.get('area') or 'Unknown'}
Address: {lead.get('address') or 'Unknown'}
Phone: {lead.get('phone') or 'Unknown'}
Has Website: {lead.get('has_website', False)}
Website URL: {lead.get('website_url') or 'None'}
Source: {lead.get('source', 'google_maps')}
Notes: {lead.get('notes') or 'None'}"""

    # 3. Call LLM
    response = await call_llm("xiaomi/mimo-v2.5", SYSTEM_PROMPT, user_prompt)

    # 4. Parse response
    profile_data = parse_json_response(response)

    # 5. Insert business profile
    profile_record = {
        "lead_id": lead_id,
        "business_summary": profile_data.get("business_summary"),
        "target_audience": profile_data.get("target_audience"),
        "estimated_size": profile_data.get("estimated_size", "small"),
        "website_pitch": profile_data.get("website_pitch"),
        "recommended_pages": profile_data.get("recommended_pages", ["home", "about", "contact"]),
        "color_notes": profile_data.get("color_notes"),
        "tone_notes": profile_data.get("tone_notes"),
        "price_recommendation_ngn": profile_data.get("price_recommendation_ngn", 150000),
    }

    result = sb.table("business_profiles").insert(profile_record).execute()

    # 6. Update lead status
    sb.table("leads").update({
        "status": "profiled",
        "pipeline_stage": "profiled"
    }).eq("id", lead_id).execute()

    # 7. Log pipeline event
    sb.table("pipeline_events").insert({
        "lead_id": lead_id,
        "agent": "scribe",
        "event_type": "profile_written",
        "summary": f"Profiled {lead['business_name']}",
        "details": profile_data,
        "success": True
    }).execute()

    return {
        "profile_id": result.data[0]["id"],
        "lead_id": lead_id,
        "status": "profiled",
        "business_summary": profile_data.get("business_summary"),
        "price_recommendation_ngn": profile_data.get("price_recommendation_ngn")
    }
