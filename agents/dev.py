"""Dev agent — generates website specifications from business profiles."""
from lib.supabase import get_supabase
from lib.llm import call_llm, parse_json_response

SYSTEM_PROMPT = """You are Dev, a website specification generator for Nigerian businesses.
Given a business profile, generate a complete website specification.

Return ONLY a JSON object (no markdown, no explanation):
{
  "site_type": "html",
  "pages": [
    {
      "name": "home",
      "path": "/",
      "sections": ["hero", "about", "services", "contact"],
      "content": {
        "hero_headline": "Headline for the business",
        "hero_subheadline": "Supporting text",
        "about_heading": "About Us",
        "about_text": "Full paragraph about the business",
        "services_heading": "Our Services",
        "services": [
          {"name": "Service 1", "description": "Description", "price": "₦X,XXX"}
        ],
        "cta_text": "Call Us Now",
        "phone": "+234..."
      }
    }
  ],
  "color_palette": {
    "primary": "#1a3a5c",
    "secondary": "#7eb8da",
    "accent": "#3b82f6",
    "background": "#05080f",
    "text": "#f1f5f9"
  },
  "content": {
    "business_name": "Business Name",
    "tagline": "Short tagline",
    "phone": "+234...",
    "address": "Full address",
    "city": "Lagos",
    "map_query": "Business Name, Area, Lagos, Nigeria"
  }
}

Rules:
- Generate COMPLETE content — no placeholders like [INSERT HERE]
- HTML site_type for ≤3 pages, nextjs for 4+ pages
- All content must be in English
- Include realistic Nigerian pricing in ₦
- CTA buttons: "Call Us Now", "Book Appointment", "Order Now", "WhatsApp Us" (pick appropriate)
- Color palette should match the business (restaurant=warm, salon=elegant, etc.)
- Each page needs full copywritten content for every section
- hero_headline should be catchy and specific to the business
- Return ONLY valid JSON"""


async def run_dev(lead_id: str, path: str = "website") -> dict:
    """Generate a website specification and save to specs + projects tables."""
    sb = get_supabase()

    # 1. Load lead
    lead_resp = sb.table("leads").select("*").eq("id", lead_id).execute()
    if not lead_resp.data:
        raise ValueError(f"Lead {lead_id} not found")
    lead = lead_resp.data[0]

    # 2. Load business profile
    profile_resp = sb.table("business_profiles").select("*").eq("lead_id", lead_id).execute()
    if not profile_resp.data:
        raise ValueError(f"Business profile not found for lead {lead_id}. Run Scribe first.")
    profile = profile_resp.data[0]

    # 3. Build context for LLM
    user_prompt = f"""Generate a website specification for this business:

BUSINESS INFO:
Name: {lead['business_name']}
Category: {lead['category']}
City: {lead['city']}
Area: {lead.get('area') or 'Unknown'}
Address: {lead.get('address') or 'Unknown'}
Phone: {lead.get('phone') or 'Unknown'}

PROFILE:
Summary: {profile.get('business_summary', 'Unknown')}
Target Audience: {profile.get('target_audience', 'Unknown')}
Size: {profile.get('estimated_size', 'small')}
Recommended Pages: {profile.get('recommended_pages', ['home', 'about', 'contact'])}
Color Notes: {profile.get('color_notes') or 'None'}
Tone: {profile.get('tone_notes') or 'Professional'}
Price Range: ₦{profile.get('price_recommendation_ngn', 150000)}

Generate the full website specification with complete copywritten content for every section of every page."""

    # 4. Call LLM
    response = await call_llm("xiaomi/mimo-v2.5", SYSTEM_PROMPT, user_prompt)

    # 5. Parse response
    spec_data = parse_json_response(response)

    # 6. Insert spec
    spec_record = {
        "lead_id": lead_id,
        "profile_id": profile["id"],
        "site_type": spec_data.get("site_type", "html"),
        "pages": spec_data.get("pages"),
        "color_palette": spec_data.get("color_palette"),
        "content": spec_data.get("content"),
        "tech_stack": (
            ["html", "css", "javascript"]
            if spec_data.get("site_type") == "html"
            else ["nextjs", "react", "tailwindcss"]
        ),
        "status": "draft"
    }

    spec_result = sb.table("specs").insert(spec_record).execute()
    spec_id = spec_result.data[0]["id"]

    # 7. Create project record
    price = profile.get("price_recommendation_ngn", 150000)
    project_record = {
        "lead_id": lead_id,
        "spec_id": spec_id,
        "business_name": lead["business_name"],
        "category": lead["category"],
        "status": "spec_written",
        "price_ngn": price,
        "price_usd": round(price / 1500),  # Approximate NGN→USD
    }
    sb.table("projects").insert(project_record).execute()

    # 8. Update lead status
    sb.table("leads").update({
        "status": "spec_written",
        "pipeline_stage": "built"
    }).eq("id", lead_id).execute()

    # 9. Log pipeline event
    sb.table("pipeline_events").insert({
        "lead_id": lead_id,
        "agent": "dev",
        "event_type": "spec_generated",
        "summary": f"Generated website spec for {lead['business_name']}",
        "details": {
            "spec_id": spec_id,
            "site_type": spec_data.get("site_type"),
            "pages_count": len(spec_data.get("pages", [])),
            "price_ngn": price,
        },
        "success": True
    }).execute()

    return {
        "spec_id": spec_id,
        "lead_id": lead_id,
        "status": "spec_written",
        "site_type": spec_data.get("site_type"),
        "pages_count": len(spec_data.get("pages", [])),
        "price_ngn": price,
    }
