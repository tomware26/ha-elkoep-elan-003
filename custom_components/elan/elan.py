import hashlib, json, os, sys, time, urllib.request, http.cookiejar
from concurrent.futures import ThreadPoolExecutor

CONFIG_DIR = "/config" if os.path.exists("/config/secrets.yaml") else "/homeassistant"
COOKIE_FILE = os.path.join(CONFIG_DIR, "custom_components", "elan", ".elan_cookie") if os.path.exists(os.path.join(CONFIG_DIR, "custom_components", "elan")) else os.path.join(CONFIG_DIR, ".elan_cookie")
TMP_DIR = "/dev/shm" if os.path.exists("/dev/shm") else os.path.dirname(__file__)
CACHE_FILE = os.path.join(TMP_DIR, ".elan_cache.json")

def write_cache_atomic(data):
    tmp_file = f"{CACHE_FILE}.tmp"
    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_file, CACHE_FILE)
    except Exception:
        pass

def load_secrets():
    res = {"elan_ip": "192.168.1.3", "elan_user": "admin", "elan_pass": ""}
    path = os.path.join(CONFIG_DIR, "secrets.yaml")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or ":" not in line:
                    continue
                k, v = line.split(":", 1)
                k = k.strip()
                if k in res:
                    res[k] = v.strip().strip('"').strip("'")
    return res

def get_opener(cfg, force_login=False):
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    if not force_login and os.path.exists(COOKIE_FILE):
        with open(COOKIE_FILE, "r") as f:
            c = f.read().strip()
        if c:
            opener.addheaders = [("Cookie", c)]
            return opener
    key = hashlib.sha1(cfg["elan_pass"].encode()).hexdigest()
    data = f"name={cfg['elan_user']}&key={key}".encode()
    opener.open(f"http://{cfg['elan_ip']}/login", data=data, timeout=5)
    for cookie in cj:
        if cookie.name == "AuthAPI":
            with open(COOKIE_FILE, "w") as f:
                f.write(f"AuthAPI={cookie.value}")
            break
    return opener

def api_req(cfg, path, payload=None):
    for attempt in range(3):
        opener = get_opener(cfg, force_login=(attempt == 1))
        url = f"http://{cfg['elan_ip']}{path}"
        try:
            if payload is not None:
                req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="PUT")
                req.add_header("Content-Type", "application/json")
                with opener.open(req, timeout=5) as r:
                    return r.read().decode()
            else:
                with opener.open(url, timeout=5) as r:
                    return r.read().decode()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and attempt == 0:
                continue
            raise
        except Exception:
            if attempt < 2:
                time.sleep(0.2)
                continue
            raise

def update_cache_from_elan(cfg, dev_id):
    """Bleskově stáhne skutečný stav POUZE tohoto jednoho zařízení z eLANu a uloží ho do cache."""
    try:
        raw_state = api_req(cfg, f"/api/devices/{dev_id}/state")
        st = json.loads(raw_state)
        
        data = {}
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
                
        if "devices" not in data:
            data["devices"] = {}
            
        data["devices"][dev_id] = st
        
        if "open valve" in st:
            v_max = 0.0
            v_sum = 0.0
            for d in data["devices"].values():
                if isinstance(d, dict) and "open valve" in d:
                    try:
                        val = float(d["open valve"])
                        v_sum = round(v_sum + val, 1)
                        if val > v_max:
                            v_max = val
                    except (ValueError, TypeError):
                        pass
            data["valve_max"] = v_max
            data["valve_sum"] = v_sum

        write_cache_atomic(data)
            
    except Exception:
        pass

def get_all(cfg):
    old_data = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                old_data = json.load(f)
        except Exception:
            old_data = {}

    old_devices = old_data.get("devices", {})
    fail_count = old_data.get("fail_count", 0)

    try:
        devs = json.loads(api_req(cfg, "/api/devices"))
    except Exception:
        fail_count += 1
        if old_devices and fail_count < 3:
            old_data["fail_count"] = fail_count
            write_cache_atomic(old_data)
            print(json.dumps(old_data))
            return

        out = {"devices": {}, "valve_max": 0.0, "valve_sum": 0.0, "fail_count": fail_count}
        write_cache_atomic(out)
        print(json.dumps(out))
        return

    out = {"devices": {}, "valve_max": 0.0, "valve_sum": 0.0, "fail_count": 0}

    def fetch_one(dev_id):
        time.sleep(0.1)
        try:
            st = json.loads(api_req(cfg, f"/api/devices/{dev_id}/state"))
            st["_err"] = 0
            return dev_id, st
        except Exception:
            prev = old_devices.get(dev_id, {})
            err_cnt = prev.get("_err", 0) + 1
            if prev and not prev.get("error") and err_cnt < 3:
                kept = dict(prev)
                kept["_err"] = err_cnt
                return dev_id, kept
            return dev_id, {"error": True}

    with ThreadPoolExecutor(max_workers=1) as pool:
        for dev_id, st in pool.map(fetch_one, devs.keys()):
            out["devices"][dev_id] = st
            if "open valve" in st:
                try:
                    v = float(st["open valve"])
                    out["valve_sum"] = round(out["valve_sum"] + v, 1)
                    if v > out["valve_max"]:
                        out["valve_max"] = v
                except (ValueError, TypeError):
                    pass

    write_cache_atomic(out)
    print(json.dumps(out))

def main():
    cfg = load_secrets()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "state"
    
    if cmd == "state":
        get_all(cfg)
        
    elif cmd == "state_cached":
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        print(content)
                        return
            except Exception:
                pass
        print(json.dumps({"devices": {}, "valve_max": 0.0, "valve_sum": 0.0}))
            
    elif cmd == "set":
        dev_id = sys.argv[2]
        payload = json.loads(sys.argv[3])
        api_req(cfg, f"/api/devices/{dev_id}", payload)
        time.sleep(0.3)
        update_cache_from_elan(cfg, dev_id)
            
    elif cmd == "set_hca_temp":
        hca_id = sys.argv[2]
        head_id = sys.argv[3]
        target_temp = float(sys.argv[4])
        
        try:
            st = json.loads(api_req(cfg, f"/api/devices/{hca_id}/state"))
            curr_req = float(st.get("requested temperature", target_temp))
            curr_corr = float(st.get("correction", 0.0))
            base_temp = curr_req - curr_corr
            
            new_correction = round((target_temp - base_temp) * 2) / 2
            new_correction = max(-5.0, min(5.0, new_correction))
            
            api_req(cfg, f"/api/devices/{hca_id}", {"controll": 4})
            time.sleep(0.5)
            api_req(cfg, f"/api/devices/{hca_id}", {"correction": new_correction})
            
            time.sleep(0.3)
            update_cache_from_elan(cfg, hca_id)
            
        except Exception as e:
            print(f"Chyba při nastavování HCA teploty: {e}")

    elif cmd == "scene":
        sc_id = sys.argv[2]
        try:
            scene_text = api_req(cfg, f"/api/scenes/{sc_id}")
            scene_info = json.loads(scene_text)
            actions = scene_info.get("actions", [])
            for action_item in actions:
                for dev_id, payload in action_item.items():
                    try:
                        api_req(cfg, f"/api/devices/{dev_id}", payload)
                        time.sleep(0.05)
                        update_cache_from_elan(cfg, dev_id)
                    except Exception:
                        pass
        except Exception as e:
            print(f"Chyba při spouštění scény: {e}")

if __name__ == "__main__":
    main()
