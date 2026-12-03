#!/bin/bash
set -euo pipefail

MODULE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd -- "${MODULE_DIR}/.." && pwd)"
STATE_DIR="${BASE_DIR}/state"
LOG_DIR="${BASE_DIR}/logs"
CONFIG_FILE="${BASE_DIR}/configs/config.json"

ACTION_FILE="${STATE_DIR}/action"
LAST_COMMAND_FILE="${STATE_DIR}/last_command"
LAST_RESULT_FILE="${STATE_DIR}/last_result"
LAST_MESSAGE_FILE="${STATE_DIR}/last_message"
LAST_UPDATED_FILE="${STATE_DIR}/last_updated"
HISTORY_FILE="${STATE_DIR}/history.json"
HISTORY_LOCK_FILE="${STATE_DIR}/history.lock"
COMMAND_LOG_FILE="${LOG_DIR}/commands.log"

control_helper() {
    if [[ -n "${HOMELAB_HELPER_EXECUTABLE:-}" ]]; then
        "${HOMELAB_HELPER_EXECUTABLE}" control-helper "$@"
    else
        python3 "${BASE_DIR}/../shared_modules/control_helpers.py" "$@"
    fi
}

json_get() {
    control_helper json-get -- "$CONFIG_FILE" "$1"
}

TOPIC_POWER="$(json_get topics.status_power)"
TOPIC_ACTION="$(json_get topics.status_action)"
TOPIC_LAST_COMMAND="$(json_get topics.status_last_command)"
TOPIC_LAST_RESULT="$(json_get topics.status_last_result)"
TOPIC_LAST_MESSAGE="$(json_get topics.status_last_message)"
TOPIC_LAST_UPDATED="$(json_get topics.status_last_updated)"
TOPIC_HISTORY="$(json_get topics.status_history)"
HISTORY_MAX_ENTRIES="$(json_get timing.history_max_entries)"


ensure_dirs() {
    mkdir -p "${STATE_DIR}"
    mkdir -p "${LOG_DIR}"
}

timestamp_now() {
    date '+%Y-%m-%dT%H:%M:%S'
}

mqtt_pub() {
    local topic="$1"
    local payload="$2"

    [[ -n "${topic}" ]] || return 0

    # Keep payload bytes on stdin and credentials in the existing JSON config.
    # The shared Python helper owns all MQTT transport and reports failure via rc.
    local -a publisher
    if [[ -n "${HOMELAB_HELPER_EXECUTABLE:-}" ]]; then
        publisher=("${HOMELAB_HELPER_EXECUTABLE}" mqtt)
    else
        publisher=(python3 "${BASE_DIR}/../shared_modules/mqtt.py")
    fi
    printf '%s' "${payload}" | "${publisher[@]}" \
        --config "${CONFIG_FILE}" --topic "${topic}" --qos 1 --retain > /dev/null
}

write_action() {
    local value="$1"
    ensure_dirs
    printf '%s\n' "${value}" > "${ACTION_FILE}"
}

append_command_history() {
    local command="$1"
    local result="$2"
    local message="$3"
    local timestamp="$4"

    ensure_dirs
    control_helper append-history -- \
        "${HISTORY_FILE}" "${HISTORY_LOCK_FILE}" "${HISTORY_MAX_ENTRIES}" \
        "${command}" "${result}" "${message}" "${timestamp}"
}

history_payload() {
    control_helper history-payload -- "${HISTORY_FILE}"
}

publish_history() {
    [[ -n "${TOPIC_HISTORY}" ]] || return 0
    mqtt_pub "${TOPIC_HISTORY}" "$(history_payload)"
}

write_command_status() {
    local command="$1"
    local result="$2"
    local message="$3"
    local now
    now="$(timestamp_now)"

    ensure_dirs

    printf '%s\n' "${command}" > "${LAST_COMMAND_FILE}"
    printf '%s\n' "${result}" > "${LAST_RESULT_FILE}"
    printf '%s\n' "${message}" > "${LAST_MESSAGE_FILE}"
    printf '%s\n' "${now}" > "${LAST_UPDATED_FILE}"

    printf '%s | command=%s | result=%s | message=%s\n' \
        "${now}" "${command}" "${result}" "${message}" >> "${COMMAND_LOG_FILE}"

    # Every status/message transition is a history event immediately. This
    # preserves intermediate running/success/failure messages that would be
    # overwritten if history were only captured on the next boot.
    append_command_history "${command}" "${result}" "${message}" "${now}"

    mqtt_pub "${TOPIC_LAST_COMMAND}" "${command}"
    mqtt_pub "${TOPIC_LAST_RESULT}" "${result}"
    mqtt_pub "${TOPIC_LAST_MESSAGE}" "${message}"
    mqtt_pub "${TOPIC_LAST_UPDATED}" "${now}"
    publish_history
}

set_idle() {
    write_action "idle"
    mqtt_pub "${TOPIC_ACTION}" "idle"
}

set_shutdown_pending() {
    write_action "shutdown_pending"
    mqtt_pub "${TOPIC_ACTION}" "shutdown_pending"
}

set_reboot_pending() {
    write_action "reboot_pending"
    mqtt_pub "${TOPIC_ACTION}" "reboot_pending"
}
