from supabase import create_client
import os

_url = os.environ["SUPABASE_URL"]
_key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]

_client = None

def get_supabase():
    global _client
    if _client is None:
        _client = create_client(_url, _key)
    return _client
