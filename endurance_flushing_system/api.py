import frappe
import requests
import base64

@frappe.whitelist(allow_guest=True)
def fetch_sensor_data(setup_data):
    try:
        if not setup_data:
            return {"error": "No setup data provided."}

        setup_data = frappe.parse_json(setup_data)
        url = "http://172.16.125.215:8086/query"
        username = "admin"
        password = "admin@123"
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()

        readings = []

        # -----------------------
        # 1. Fetch NAS reading once
        # -----------------------
        nas_query = """
            SELECT last("40004") AS "SerialNumber",
                   last("40033") AS "temperature",
                   last("40034") AS "RH",
                   last("40056") AS "A",
                   last("40057") AS "B",
                   last("40058") AS "C"
            FROM "Ficus-GW"
            WHERE "name" = 'nas'
              AND time > now() - 5m
        """

        nas_params = {"db": "Org_LnT", "q": nas_query}
        nas_headers = {
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json"
        }

        nas_reading = {}
        try:
            nas_response = requests.get(url, params=nas_params, headers=nas_headers, timeout=10, verify=False)
            if nas_response.status_code == 200:
                nas_result = nas_response.json()
                series_data = nas_result.get("results", [{}])[0].get("series", [])

                if series_data:
                    columns = series_data[0].get("columns", [])
                    values = series_data[0].get("values", [])
                    if values:
                        latest_row = values[-1]
                        col_map = dict(zip(columns, latest_row))  # map column name -> value
                        nas_reading = {
                            "SerialNumber": col_map.get("SerialNumber"),
                            "temperature": col_map.get("temperature"),
                            "RH": col_map.get("RH"),
                            "A": col_map.get("A"),
                            "B": col_map.get("B"),
                            "C": col_map.get("C")
                        }
        except requests.RequestException as req_err:
            frappe.log_error(f"Request error for NAS: {req_err}")

        # -----------------------
        # 2. Loop setups, fetch sensors + NAS row for each setup
        # -----------------------
        for row in setup_data:
            setup_master_name = row.get("setup_master")
            if not setup_master_name:
                continue

            setup_doc = frappe.get_doc("Setup", setup_master_name)
            if not setup_doc.is_on:
                continue

            # Normal sensors
            for sensor_row in setup_doc.sensors:
                sensor_group = sensor_row.sensor_group
                sensor_label = sensor_row.label
                sensor_key_id = sensor_row.custom_sensor_key_id
                field = sensor_row.custom_field or "AI1"
                gateway = sensor_row.custom_gateway or "Ficus-GW"

                if not sensor_key_id:
                    continue

                params = {
                    "db": "Org_LnT",
                    "q": f'SELECT "{field}" FROM "{gateway}" WHERE time > now() - 10s AND "name"=\'{sensor_group}\''
                }

                headers = {
                    "Authorization": f"Basic {credentials}",
                    "Accept": "application/json"
                }

                try:
                    response = requests.get(url, params=params, headers=headers, timeout=10, verify=False)
                except requests.RequestException as req_err:
                    frappe.log_error(f"Request error for sensor {sensor_label}: {req_err}")
                    continue

                if response.status_code == 200:
                    result = response.json()
                    series_data = result.get("results", [{}])[0].get("series", [])

                    if series_data:
                        columns = series_data[0].get("columns", [])
                        values = series_data[0].get("values", [])

                        if field in columns and values:
                            field_index = columns.index(field)
                            latest_row = values[-1]

                            if field_index < len(latest_row):
                                sensor_value = latest_row[field_index]

                                readings.append({
                                    "setup": setup_master_name,
                                    "sensor_group": sensor_group,
                                    "sensor_label": sensor_label,
                                    "custom_reading_value": sensor_value
                                })

            # NAS row for this setup
            if nas_reading:
                readings.append({
                    "setup": setup_master_name,
                    "sensor_group": "NAS",
                    "sensor_label": "NASISO",
                    "custom_nas_temperature": nas_reading.get("temperature"),
                    "custom_nas_rh": nas_reading.get("RH"),
                    "custom_nas_a": nas_reading.get("A"),
                    "custom_nas_b": nas_reading.get("B"),
                    "custom_nas_c": nas_reading.get("C")
                })

        return readings

    except Exception as e:
        frappe.log_error(f"Error fetching sensor data: {str(e)}")
        return {"error": f"An error occurred: {str(e)}"}

