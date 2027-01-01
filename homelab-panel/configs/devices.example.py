#!/usr/bin/env python3

# ============================================================
# REMOTE ENHEDER
# ============================================================
# Alle entries i mqtt_controls.buttons bliver automatisk:
#   1. vist som knap i Homelab Panel,
#   2. accepteret som allow-listet panel-command,
#   3. oprettet som Home Assistant MQTT Discovery button når HA er enabled.
# Payload skal samtidig findes i homelab-control/configs/config.json -> commands på den
# remote enhed. Arbitrære shell-kommandoer accepteres aldrig fra MQTT.
# confirm er kun en browser-dialog; Home Assistant viser ikke denne dialog.
# Brug $TITLE som standard i ikke-tomme confirm-tekster; panelet erstatter det med enhedens title.
# Alle tilgængelige device/button-felter er forklaret i README.md.

REMOTE_DEVICES = {
    "example_server": {
        "title": "Example Server",
        # unknown = ingen fejlmarkering før panelet har lært en forventet state.
        # Panel actions opdaterer automatisk forventet state for power/reboot.
        "expected_state_default": "unknown",

        "wol": {
            "enabled": True,
            "label": "Tænd Example Server",
            "mac": "AA:BB:CC:DD:EE:FF",
            "ip": "192.0.2.53",
            "confirm": "Er du sikker på at du vil tænde '$TITLE'?",
            # Retry er valgfri. Når enabled=True fortsætter panelet indtil ping
            # svarer, max_attempts nås eller brugeren trykker Annuller WoL.
            "retry": {
                "enabled": True,
                "interval_seconds": 15,
                "max_attempts": 20,
                "wait_for_mqtt_seconds": 120
            }
        },

        "status": {
            "power_topic": "example-server/status/power",
            "action_topic": "example-server/status/action",
            "hostname_topic": "example-server/status/hostname",
            "uptime_topic": "example-server/status/uptime",
            "last_command_topic": "example-server/status/last_command",
            "last_result_topic": "example-server/status/last_result",
            "last_message_topic": "example-server/status/last_message",
            "last_updated_topic": "example-server/status/last_updated",
            "history_topic": "example-server/status/history",
            "jobs_topic": "example-server/status/jobs",
            "boot_id_topic": "example-server/status/boot_id",
            "boot_time_topic": "example-server/status/boot_time",
        },

        "confirmation": {
            # Fallback physical-confirmation deadlines when a button does not
            # define job_timeout_seconds.
            "shutdown_timeout_seconds": 60,
            "reboot_timeout_seconds": 60
        },

        "mqtt_controls": {
            "title": "Example Server kontrol",
            "topic": "example-server/control/power",
            # Panelet sender altid JSON med command+job_id+source, så
            # Homelab Control kan rapportere resultat på det samme job.
            "buttons": [
                {
                    "id": "shutdown_delay",
                    "label": "Sluk om 1 minut",
                    "payload": "shutdown_delay",
                    "category": "power",
                    "confirmation": "shutdown",
                    # Optional panel lifecycle deadline. When this expires while
                    # the job is still active it becomes timed_out (not failure).
                    "job_timeout_seconds": 60,
                    "color": "warn",
                    "icon": "⚠️",
                    "confirm": "Er du sikker på at du vil slukke '$TITLE' om 1 minut?"
                },
                {
                    "id": "shutdown_cancel",
                    "label": "Annullér slukning",
                    "payload": "shutdown_cancel",
                    "category": "power",
                    "confirmation": "none",
                    "color": "danger",
                    "icon": "⛔",
                    "confirm": ""
                },
                {
                    "id": "reboot_delay",
                    "label": "Genstart om 1 minut",
                    "payload": "reboot_delay",
                    "category": "power",
                    "confirmation": "reboot",
                    "job_timeout_seconds": 60,
                    "color": "warn",
                    "icon": "🔄",
                    "confirm": "Er du sikker på at du vil genstarte '$TITLE' om 1 minut?"
                },
                {
                    "id": "reboot_cancel",
                    "label": "Annullér genstart",
                    "payload": "reboot_cancel",
                    "category": "power",
                    "confirmation": "none",
                    "color": "danger",
                    "icon": "⛔",
                    "confirm": ""
                },
                # Eksempel på et generisk allow-listet job. Opret tilsvarende
                # run_watchtower command i remote homelab-control/configs/config.json.
                {
                    "id": "run_watchtower",
                    "label": "Kør Watchtower",
                    "payload": "run_watchtower",
                    "category": "maintenance",
                    "confirmation": "none",
                    "color": "ok",
                    "icon": "🐳",
                    "confirm": "Kør Watchtower på '$TITLE'?"
                },
            ],
        },
    },

    "nas": {
        "title": "NAS",
        "expected_state_default": "unknown",
        "wol": {
            "enabled": True,
            "label": "Tænd NAS",
            "mac": "11:22:33:44:55:66",
            "ip": "192.0.2.20",
            "confirm": "Er du sikker på at du vil tænde '$TITLE'?",
            "retry": {"enabled": False, "interval_seconds": 15, "max_attempts": 20, "wait_for_mqtt_seconds": 120}
        },
        "status": {
            "power_topic": "",
            "action_topic": "",
            "hostname_topic": "",
            "uptime_topic": "",
            "last_command_topic": "",
            "last_result_topic": "",
            "last_message_topic": "",
            "last_updated_topic": "",
            "history_topic": "",
            "jobs_topic": "",
            "boot_id_topic": "",
            "boot_time_topic": "",
        },
        "mqtt_controls": None,
    },

    "proxmox_node": {
        "title": "Proxmox-node",
        "expected_state_default": "unknown",
        "wol": {
            "enabled": True,
            "label": "Tænd Proxmox-node",
            "mac": "77:88:99:AA:BB:CC",
            "ip": "192.0.2.30",
            "confirm": "Er du sikker på at du vil tænde '$TITLE'?",
            "retry": {"enabled": False, "interval_seconds": 15, "max_attempts": 20, "wait_for_mqtt_seconds": 120}
        },
        "status": {
            "power_topic": "",
            "action_topic": "",
            "hostname_topic": "",
            "uptime_topic": "",
            "last_command_topic": "",
            "last_result_topic": "",
            "last_message_topic": "",
            "last_updated_topic": "",
            "history_topic": "",
            "jobs_topic": "",
            "boot_id_topic": "",
            "boot_time_topic": "",
        },
        "mqtt_controls": None,
    },
}

# ============================================================
# LOKAL KONTROL FOR HOMELAB-SERVEREN
# ============================================================
# Alle buttons bliver også Home Assistant-knapper, når HA discovery er aktiveret.
# HA sender kun button.id med target=local; script vælges fra denne allow-list.
# De samme scripts, path-checks og root/sudo-rettigheder bruges som på websiden.

LOCAL_SERVER = {
    # Overskrift på den lokale sektion i Homelab Panel-websiden.
    "title": "Lokal enhedskontrol",
    # Navnet på den lokale enhed i Home Assistant. Brug maskinens rigtige navn,
    # f.eks. "Panel Host", så HA viser f.eks. "Panel Host Sluk om 1 minut".
    "name": "Homelab Panel Host",
    "buttons": [
        {
            "id": "shutdown_delay",
            "label": "Sluk om 1 minut",
            "script": "shutdown_delay.sh",
            "color": "warn",
            "icon": "⚠️",
            "confirm": "Er du sikker på at du vil slukke '$TITLE' om 1 minut?"
        },
        {
            "id": "shutdown_cancel",
            "label": "Annullér slukning",
            "script": "shutdown_cancel.sh",
            "color": "danger",
            "icon": "⛔",
            "confirm": ""
        },
        {
            "id": "reboot_delay",
            "label": "Genstart om 1 minut",
            "script": "reboot_delay.sh",
            "color": "warn",
            "icon": "🔄",
            "confirm": "Er du sikker på at du vil genstarte '$TITLE' om 1 minut?"
        },
        {
            "id": "reboot_cancel",
            "label": "Annullér genstart",
            "script": "reboot_cancel.sh",
            "color": "danger",
            "icon": "⛔",
            "confirm": ""
        },
    ],
}
