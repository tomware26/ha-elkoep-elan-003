import json, os, sys

script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)
import elan

cfg = elan.load_secrets()
devs = json.loads(elan.api_req(cfg, "/api/devices"))
scenes = json.loads(elan.api_req(cfg, "/api/scenes"))

lines = [
    "shell_command:",
    "  elan_set: >-",
    "    python3 /config/custom_components/elan/elan.py set '{{ device_id }}' '{{ payload }}'",
    "  elan_set_hca_temp: >-",
    "    python3 /config/custom_components/elan/elan.py set_hca_temp '{{ hca_id }}' '{{ head_id }}' '{{ temp }}'",
    "  elan_scene: >-",
    "    python3 /config/custom_components/elan/elan.py scene '{{ scene_id }}'",
    "  elan_poll_full: >-",
    "    python3 /config/custom_components/elan/elan.py state",
    "",
    "command_line:",
    "  - sensor:",
    "      name: eLAN Data",
    "      unique_id: elan_master_data",
    "      command: python3 /config/custom_components/elan/elan.py state_cached",
    "      scan_interval: 60",
    "      command_timeout: 10",
    "      value_template: '{{ value_json.valve_max }}'",
    "      unit_of_measurement: '%'",
    "      json_attributes:",
    "        - devices",
    "        - valve_max",
    "        - valve_sum",
    "",
    "automation:",
    "  - alias: 'eLAN Periodicky dotaz site'",
    "    mode: single",
    "    trigger:",
    "      - trigger: time_pattern",
    "        minutes: '/1'",
    "      - trigger: homeassistant",
    "        event: start",
    "    action:",
    "      - action: shell_command.elan_poll_full",
    "      - action: homeassistant.update_entity",
    "        target:",
    "          entity_id: sensor.elan_data",
    "",
    "template:",
    "  - sensor:",
    "      - name: 'eLAN Ventily Maximum'",
    "        unique_id: elan_valve_max",
    "        unit_of_measurement: '%'",
    "        state: \"{{ state_attr('sensor.elan_data', 'valve_max') }}\"",
    "      - name: 'eLAN Ventily Součet'",
    "        unique_id: elan_valve_sum",
    "        unit_of_measurement: '%'",
    "        state: \"{{ state_attr('sensor.elan_data', 'valve_sum') }}\"",
]

binary_sensors = []
selects = []
numbers = []
lights = []
switches = []
buttons = []

for dev_id in devs.keys():
    info = json.loads(elan.api_req(cfg, f"/api/devices/{dev_id}"))
    di = info.get("device info", {})
    label = di.get("label", f"eLAN {dev_id}").replace("'", "")
    dtype = di.get("type", "")
    ptype = di.get("product type", "")

    if dev_id == "35736":
        lines.extend([
            f"      - name: '{label} Požadavek'",
            f"        unique_id: elan_{dev_id}_req",
            f"        availability: \"{{{{ 'on' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        icon: \"{{{{ 'mdi:fire' if (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('on', false) else 'mdi:fire-off' }}}}\"",
            f"        state: \"{{{{ 'Topí' if (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('on', false) else 'Netopí' }}}}\"",
        ])
        continue

    if ptype == "HeatCoolArea" or dtype == "temperature regulation area":
        h_devs = info.get("heating devices", [])
        head_id = str(h_devs[0]["id"]) if h_devs else ""
        lines.extend([
            f"      - name: '{label} Teplota'",
            f"        unique_id: elan_{dev_id}_temp",
            f"        unit_of_measurement: '°C'",
            f"        device_class: temperature",
            f"        availability: \"{{{{ 'temperature' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('temperature') }}}}\"",
        ])
        binary_sensors.extend([
            f"      - name: '{label} Topí'",
            f"        unique_id: elan_{dev_id}_heating",
            f"        device_class: heat",
            f"        availability: \"{{{{ 'heating' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('heating', false) }}}}\"",
        ])
        switches.extend([
            f"      - name: '{label} Zapnuto'",
            f"        unique_id: elan_{dev_id}_power",
            f"        availability: \"{{{{ 'power' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ ((state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('power', 0) | int(0)) == 1 }}}}\"",
            f"        turn_on:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"power\": 1}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
            f"        turn_off:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"power\": 0}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
        ])
        numbers.extend([
            f"      - name: '{label} Požadovaná teplota'",
            f"        unique_id: elan_{dev_id}_req_temp",
            f"        unit_of_measurement: '°C'",
            f"        min: 5",
            f"        max: 30",
            f"        step: 0.5",
            f"        availability: \"{{{{ 'requested temperature' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('requested temperature') }}}}\"",
            f"        set_value:",
            f"          - action: shell_command.elan_set_hca_temp",
            f"            data:",
            f"              hca_id: '{dev_id}'",
            f"              head_id: '{head_id}'",
            f"              temp: '{{{{ value }}}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
        ])
        selects.extend([
            f"      - name: '{label} Režim'",
            f"        unique_id: elan_{dev_id}_mode",
            f"        availability: \"{{{{ 'controll' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        options: \"{{{{ ['Týdenní rozvrh', 'Svátky rozvrh', 'Manuálně (držet)', 'Manuálně (do změny)'] }}}}\"",
            f"        state: >-",
            f"          {{% set dev_data = state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}}) %}}",
            f"          {{% set c = dev_data.get('controll') | int(0) %}}",
            f"          {{{{ {{1: 'Týdenní rozvrh', 2: 'Svátky rozvrh', 3: 'Manuálně (držet)', 4: 'Manuálně (do změny)'}}.get(c, 'unknown') }}}}",
            f"        select_option:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: >-",
            f"                {{% set map = {{'Týdenní rozvrh': 1, 'Svátky rozvrh': 2, 'Manuálně (držet)': 3, 'Manuálně (do změny)': 4}} %}}",
            f"                {{{{ {{\"controll\": map.get(option, 1)}} | tojson }}}}",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
        ])
    elif ptype == "RFATV-1" or dtype == "heating":
        lines.extend([
            f"      - name: '{label} Ventil'",
            f"        unique_id: elan_{dev_id}_valve",
            f"        unit_of_measurement: '%'",
            f"        availability: \"{{{{ 'open valve' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('open valve') }}}}\"",
            f"      - name: '{label} Teplota'",
            f"        unique_id: elan_{dev_id}_temp",
            f"        unit_of_measurement: '°C'",
            f"        device_class: temperature",
            f"        availability: \"{{{{ 'temperature' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('temperature') }}}}\"",
        ])
        binary_sensors.extend([
            f"      - name: '{label} Baterie'",
            f"        unique_id: elan_{dev_id}_battery",
            f"        device_class: battery",
            f"        availability: \"{{{{ 'battery' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ not (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('battery', true) }}}}\"",
        ])
    elif dtype == "dimmed light" or ptype == "RFDEL-71B":
        lights.extend([
            f"      - name: '{label}'",
            f"        unique_id: elan_{dev_id}_light",
            f"        availability: \"{{{{ 'brightness' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ ((state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('brightness', 0) | int(0)) > 0 }}}}\"",
            f"        level: \"{{{{ (((state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('brightness', 0) | int(0)) * 2.55) | round(0) | int }}}}\"",
            f"        turn_on:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"brightness\": 100}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
            f"        turn_off:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"brightness\": 0}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
            f"        set_level:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{{{ {{\"brightness\": (((brightness / 2.55) | round(-1) | int))}} | tojson }}}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
        ])
    elif dtype in ("appliance", "gate", "light") or ptype.startswith(("RFSA", "RFSC")):
        switches.extend([
            f"      - name: '{label}'",
            f"        unique_id: elan_{dev_id}_switch",
            f"        availability: \"{{{{ 'on' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('on', false) }}}}\"",
            f"        turn_on:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"on\": true}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
            f"        turn_off:",
            f"          - action: shell_command.elan_set",
            f"            data:",
            f"              device_id: '{dev_id}'",
            f"              payload: '{{\"on\": false}}'",
            f"          - action: homeassistant.update_entity",
            f"            target:",
            f"              entity_id: sensor.elan_data",
        ])
    elif ptype == "RFSTI-11B":
        lines.extend([
            f"      - name: '{label}'",
            f"        unique_id: elan_{dev_id}_temp",
            f"        unit_of_measurement: '°C'",
            f"        device_class: temperature",
            f"        availability: \"{{{{ 'temperature' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('temperature') }}}}\"",
        ])
    elif ptype == "RFTI-10B":
        lines.extend([
            f"      - name: '{label} IN'",
            f"        unique_id: elan_{dev_id}_temp_in",
            f"        unit_of_measurement: '°C'",
            f"        device_class: temperature",
            f"        availability: \"{{{{ 'temperature IN' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('temperature IN') }}}}\"",
            f"      - name: '{label} OUT'",
            f"        unique_id: elan_{dev_id}_temp_out",
            f"        unit_of_measurement: '°C'",
            f"        device_class: temperature",
            f"        availability: \"{{{{ 'temperature OUT' in (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})) }}}}\"",
            f"        state: \"{{{{ (state_attr('sensor.elan_data', 'devices')['{dev_id}'] | default({{}})).get('temperature OUT') }}}}\"",
        ])

if binary_sensors:
    lines.append("  - binary_sensor:")
    lines.extend(binary_sensors)

if numbers:
    lines.append("  - number:")
    lines.extend(numbers)

if selects:
    lines.append("  - select:")
    lines.extend(selects)

if lights:
    lines.append("  - light:")
    lines.extend(lights)

if switches:
    lines.append("  - switch:")
    lines.extend(switches)

for sc_id in scenes.keys():
    sinfo = json.loads(elan.api_req(cfg, f"/api/scenes/{sc_id}"))
    slabel = sinfo.get("label", f"Scéna {sc_id}").replace("'", "")
    buttons.extend([
        f"      - name: 'Scéna {slabel}'",
        f"        unique_id: elan_scene_{sc_id}",
        f"        press:",
        f"          - action: shell_command.elan_scene",
        f"            data:",
        f"              scene_id: '{sc_id}'",
        f"          - action: homeassistant.update_entity",
        f"            target:",
        f"              entity_id: sensor.elan_data",
    ])

if buttons:
    lines.append("  - button:")
    lines.extend(buttons)

out_path = os.path.join(script_dir, "elan_config.yaml.proposal")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

print(f"Návrh konfigurace vygenerován do: {out_path}")
