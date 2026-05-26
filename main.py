from fastapi import FastAPI, Query, HTTPException
import cloudscraper
from bs4 import BeautifulSoup
import base64
import re
import json

app = FastAPI(title="Anime Scraper API")

FRAMEWORK_HASH = "23a97133-caf3-4eb4-9466-93d0a4ff8198"
scraper = cloudscraper.create_scraper(
    browser={'browser': 'chrome', 'platform': 'android', 'desktop': False}
)

@app.get("/extract")
def extract_links(url: str = Query(..., description="رابط حلقة الأنمي من موقع وايت أنمي")):
    response = scraper.get(url)
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=f"Fails to bypass Cloudflare on cloud, status: {response.status_code}")
        
    html_content = response.text
    soup = BeautifulSoup(html_content, "html.parser")
    
    server_names = {}
    for tag in soup.find_all("a", {"data-server-id": True}):
        server_names[tag["data-server-id"]] = tag.text.strip()
        
    zg_match = re.search(r'var\s+_zG\s*=\s*"(.*?)"', html_content)
    zh_match = re.search(r'var\s+_zH\s*=\s*"(.*?)"', html_content)
    
    if zg_match and zh_match:
        zg_decoded = base64.b64decode(zg_match.group(1)).decode('utf-8')
        zh_decoded = base64.b64decode(zh_match.group(1)).decode('utf-8')
        
        resource_registry = json.loads(zg_decoded)
        config_registry = json.loads(zh_decoded)
        
        extracted_results = []
        
        for index, resource_data in enumerate(resource_registry):
            server_id = str(index)
            name = server_names.get(server_id, f"Server ({server_id})")
            
            if isinstance(config_registry, list):
                config_settings = config_registry[index] if index < len(config_registry) else None
            else:
                config_settings = config_registry.get(server_id)
                
            if not config_settings:
                continue
                
            try:
                reversed_data = resource_data[::-1]
                cleaned_data = re.sub(r'[^A-Za-z0-9+/=]', '', reversed_data)
                
                index_key_b64 = config_settings.get('k', '')
                index_key = int(base64.b64decode(index_key_b64).decode('utf-8'))
                param_offset = config_settings.get('d', [])[index_key]
                
                final_bytes = base64.b64decode(cleaned_data)
                if param_offset > 0:
                    final_bytes = final_bytes[:-param_offset]
                    
                resolved_url = final_bytes.decode('utf-8', errors='ignore')
                
                if "yonaplay.net/embed.php?id=" in resolved_url:
                    resolved_url += f"&apiKey={FRAMEWORK_HASH}"
                    
                extracted_results.append({
                    "server_name": name,
                    "stream_url": resolved_url
                })
                
            except:
                pass
                
        return {"status": "success", "results": extracted_results}
    else:
        return {"status": "error", "message": "Variables _zG or _zH not found"}
