frappe.ui.form.on("Flushing", {
    start: function (frm) {
        let setup_data = frm.doc.setup || [];
        if (!setup_data.length) {
            frappe.msgprint("No setup data available.");
            return;
        }

        if (frm.data_interval) {
            clearInterval(frm.data_interval);
        }

        function fetchData() {
            frappe.call({
                method: "endurance_flushing_system.api.fetch_sensor_data",
                args: { setup_data: setup_data },
                callback: function (response) {
                    if (response.message) {
                        let sensor_data = response.message;

                        if (Array.isArray(sensor_data)) {
                            sensor_data.forEach((data_row) => {
                                let new_row = frm.add_child("reading");

                                new_row.setup = data_row.setup;
                                new_row.custom_time = frappe.datetime.now_datetime();

                                if (data_row.sensor_group !== "NAS") {
                                    // 🔹 Normal sensor row
                                    new_row.custom_sensor_group = data_row.sensor_group;
                                    new_row.custom_sensor_label = data_row.sensor_label;
                                    new_row.custom_reading_value = data_row.custom_reading_value || "";
                                } else {
                                    // 🔹 NAS row
                                    new_row.custom_sensor_group = "NAS";
                                    new_row.custom_sensor_label = "NASISO";
                                    new_row.custom_nas_temperature = data_row.custom_nas_temperature || "";
                                    new_row.custom_nas_rh = data_row.custom_nas_rh || "";
                                    new_row.custom_nas_a = data_row.custom_nas_a || "";
                                    new_row.custom_nas_b = data_row.custom_nas_b || "";
                                    new_row.custom_nas_c = data_row.custom_nas_c || "";
                                }

                                frm.refresh_field("reading");
                            });
                        } else {
                            frappe.msgprint("Invalid data format received.");
                        }
                    }
                }
            });
        }

        // Fetch immediately once, then every 1 min
        fetchData();
        frm.data_interval = setInterval(fetchData, 60000);
    },

    stop: function (frm) {
        if (frm.data_interval) {
            clearInterval(frm.data_interval);
            delete frm.data_interval;
        }
    },

    before_save: function (frm) {
        if (frm.data_interval) {
            clearInterval(frm.data_interval);
            frm.data_interval = null;
        }
    },

    onload_post_render: function (frm) {
        if (frm.data_interval) {
            clearInterval(frm.data_interval);
            frm.data_interval = null;
        }
    }
});

