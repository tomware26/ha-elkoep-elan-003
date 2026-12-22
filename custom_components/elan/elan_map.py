import json, os, urllib.request
from elan import load_secrets, get_opener

def explore_api(cfg):
    opener = get_opener(cfg)
    base_url = f"http://{cfg['elan_ip']}"
    
    def safe_get(path):
        try:
            url = f"{base_url}{path}" if path.startswith("/") else path
            with opener.open(url, timeout=5) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            return {"error": str(e)}

    print("Stahuji kořen API...")
    root = safe_get("/api")
    
    mapping = {"root": root, "endpoints": {}}

    # Projdeme klíče v kořenu API (rooms, devices, configuration, scenes, temperature atd.)
    if isinstance(root, dict):
        for key, endpoint_url in root.items():
            if isinstance(endpoint_url, str) and endpoint_url.startswith("http"):
                # Ořízneme base URL, ať máme relativní cestu
                rel_path = endpoint_url.replace(base_url, "")
                print(f"Prozkoumávám endpoint: {rel_path}")
                data = safe_get(rel_path)
                mapping["endpoints"][key] = {"url": rel_path, "data": data}
                
                # Pokud endpoint obsahuje seznam položek (např. devices, rooms, scenes), stáhneme detail každé položky
                if isinstance(data, dict):
                    sub_items = {}
                    for item_id, item_val in data.items():
                        # Zkusíme detekovat, zda položka obsahuje URL na detail
                        item_url = None
                        if isinstance(item_val, dict) and "url" in item_val:
                            item_url = item_val["url"]
                        elif isinstance(item_val, str) and item_val.startswith("http"):
                            item_url = item_val
                        
                        if item_url:
                            rel_item_path = item_url.replace(base_url, "")
                            sub_items[item_id] = {
                                "state_or_info": safe_get(rel_item_path),
                                # Zkusíme pohledat i /state, pokud jde o zařízení
                                "state_endpoint": safe_get(f"{rel_item_path}/state") if "devices" in rel_path else None
                            }
                        else:
                            sub_items[item_id] = item_val
                    
                    mapping["endpoints"][key]["detailed_items"] = sub_items

    out_path = os.path.join("/config/custom_components/elan", "elan_map.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=4, ensure_ascii=False)
    
    print(f"\nHotovo! Kompletní mapa API byla uložena do: {out_path}")

if __name__ == "__main__":
    cfg = load_secrets()
    explore_api(cfg)