# ElkoEP eLAN-RF-003 for Home Assistant

Local Home Assistant integration scripts for older **ElkoEP eLAN-RF-003** smart RF boxes. It communicates directly over the local network via the eLAN HTTP API without requiring cloud access.

## Features
- **Local & Fast Control:** Direct communication with eLAN-RF-003 using standard Python libraries (no external dependencies).
- **Local State Caching:** Uses `.elan_cache.json` for instant state reads (`1 ms`) and immediate updates after sending commands.
- **Supported Devices & Functions:**
  - Switches, relays, and lights
  - Heating control & HCA thermostatic heads (including target temperature correction)
  - Automatic calculation of maximum and total valve opening (`valve_max`, `valve_sum`)
  - Triggering eLAN scenes

---

## Installation

### Option 1: HACS (Recommended)
1. Open **HACS** in your Home Assistant instance.
2. Click the three dots in the top right corner and select **Custom repositories**.
3. Add the URL of this repository and select **Integration** as the category.
4. Search for **ElkoEP eLAN-RF-003** and click **Download**.

### Option 2: Manual Installation
Copy the `custom_components/elan` folder into your Home Assistant `<config directory>/custom_components/` directory.

---

## Configuration

### 1. Add Credentials to `secrets.yaml`
Add your eLAN-RF-003 IP address and login credentials to your Home Assistant `secrets.yaml` file:

```yaml
elan_ip: 192.168.1.3
elan_user: admin
elan_pass: your_password
```

### 2. Generate Home Assistant Configuration
Run the configuration generator script via SSH / Terminal inside your Home Assistant configuration directory:

```bash
python3 /config/custom_components/elan/elan_generate_config.py
```

1. The script will connect to your eLAN unit and create a proposed configuration file named **`elan_config.yaml.proposal`**.
2. Review the generated entities in `elan_config.yaml.proposal` and adjust names or settings if needed.
3. Rename the file to **`elan_config.yaml`** (keep it inside `/config/custom_components/elan/elan_config.yaml`).

### 3. Include the Package in `configuration.yaml`
Add the following lines to your `configuration.yaml` file so Home Assistant loads the generated entities:

```yaml
homeassistant:
  packages:
    elan: !include custom_components/elan/elan_config.yaml
```

4. **Restart Home Assistant** to apply the changes.

---

## Debugging & Device Inspection

If you want to inspect all raw devices, IDs, and available attributes exposed by your eLAN-RF-003 unit, run the mapping script:

```bash
python3 /config/custom_components/elan/elan_map.py
```

This will generate **`elan_map.json`**, which serves as a diagnostic overview of all detected hardware and endpoints on your eLAN box.
