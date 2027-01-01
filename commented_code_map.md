# commented_code_map.md

Current-code map for Homelab Panel. This is not release history; it explains what each current function/command/file does and why it exists.

## `homelab-panel/app.py`

| Function | What / why |
|---|---|
| `web_auth_enabled()` | Returns whether optional session login is enabled; centralizes the feature gate so routes do not implement their own auth rules. |
| `validate_web_auth_config()` | When login is enabled, rejects empty username/password/secret and password/secret values containing `CHANGE_ME`; catches incomplete setup before startup. It does not check password strength or every possible placeholder. |
| `session_authenticated()` | Checks the Flask session authentication flag; keeps password data out of the session. |
| `credentials_match()` | Compares supplied/configured username and password with constant-time comparison; reduces trivial timing leakage. |
| `require_web_login()` | Global before-request guard protecting pages, actions and JSON updates; redirects ordinary requests and returns JSON 401 for API/fetch clients. |
| `private_web_response()` | Adds private/no-store and Vary: Cookie to dynamic responses, including JSON and action results. |
| `action_response()` | Returns JSON to the initiating fetch request or preserves normal form redirect/flash behavior. |
| `build_device_status()` | Combines measured ping with current or batch-supplied MQTT/runtime/jobs. Its nested `payload_and_age()` reuses the shared MQTT resolver. Emits a stable receive timestamp rather than age text and reads per-device runtime once; never probes devices. |
| `dashboard_updates()` | Protected GET /api/dashboard returning per-browser changed fragments plus revision/instance/time metadata. |
| `run_command()` | Runs a fixed argv command with timeout and captured output; avoids shell=True and gives callers one error format. |
| `load_json_file()` | Uses PanelJsonCache to parse one version per state file, return isolated copies, and detect changes/deletion/corruption. |
| `save_json_file_atomic()` | Writes JSON via temporary file + replace; prevents readers seeing partially written state. |
| `get_device_button()` | Finds a configured mqtt_controls button by ID; the same allow-list drives web, panel MQTT, jobs and HA. |
| `resolve_confirmation_text()` | Replaces the optional `$TITLE` token with the owning device title for browser prompts; literal text remains unchanged and the template performs JSON-safe JavaScript encoding. |
| `get_device_category()` | Returns `power` for the built-in WoL actions or the configured button category for remote commands; keeps job/history categorization tied to current configuration. |
| `_device_status_cache_snapshot()` | Copies the monitor cache under lock for HA birth snapshots; keeps lock ownership in `app.py` while the HA module receives an isolated status dictionary. |
| `load_runtime_state_unlocked()` | Loads persistent per-device runtime/expected-state data; state survives panel restart. |
| `save_runtime_state_unlocked()` | Atomically saves runtime state; avoids corruption during monitor updates. |
| `get_device_runtime()` | Returns one device runtime state under lock; callers cannot mutate shared data unsafely. |
| `update_device_runtime()` | Merges per-device runtime fields under lock; skips the disk write only if every requested key already exists unchanged. Persists real/new fields immediately, reducing repeated boot-ID SD writes without write-behind risk. |
| `get_expected_state()` | Returns expected state from an optional batched runtime record or the existing live reader, then the device default; keeps planned-downtime interpretation in one function. |
| `set_expected_state()` | Persists expected state, reason and timestamp; power workflows can explain why offline is expected. |
| `load_panel_jobs_unlocked()` | Loads persistent panel-side job records; job display survives panel restarts. |
| `save_panel_jobs_unlocked()` | Caps and atomically saves panel jobs; prevents unbounded runtime growth. |
| `update_panel_job()` | Creates/updates one panel job by ID; all lifecycle writers share the same format. |
| `get_panel_jobs()` | Returns a copy of stored panel jobs for one device; protects shared state. |
| `history_contains_event()` | Checks by job ID, job status and time whether a remote job event is already stored; prevents duplicates from retained snapshots after reconnect/restart. |
| `record_device_event()` | Creates a normalized categorized history record and appends it; one event schema is used across power, MQTT, availability and jobs. |
| `active_job_status()` | Defines which lifecycle states count as active (`queued`, `running`, `waiting`, `confirming`); `timed_out` is deliberately terminal/non-active. |
| `apply_job_timeout()` | Builds a non-mutating job view that applies the optional per-button `job_timeout_seconds`, exposes a remaining-seconds counter, and converts unresolved active work to `timed_out` with an explicit note when the deadline passes. |
| `combined_device_jobs()` | Merges panel/remote sources through PanelJobsCache and applies the shared timeout evaluator with an optional batch time/source snapshot; direct monitor/HA callers retain live defaults. |
| `ping_host()` | Runs one bounded ping with Linux seconds or macOS milliseconds for `-W`; ping remains independent from MQTT. |
| `action_to_danish()` | Maps internal action states to Danish UI text while preserving unknown custom values. |
| `result_to_danish()` | Maps lifecycle/result states to Danish UI text while preserving custom values. |
| `command_to_danish()` | Maps built-in power commands to friendly Danish labels; custom command IDs still remain visible. |
| `load_panel_history_unlocked()` | Loads per-device panel event history and tolerates missing/corrupt runtime files. |
| `save_panel_history_unlocked()` | Atomically saves panel history. |
| `append_panel_history_event()` | Appends and caps one device event; prevents unlimited history growth. |
| `get_panel_history()` | Returns a copy of one device panel history under lock. |
| `clear_panel_action_state()` | Clears provisional current-card panel action; old command remains in persistent history. |
| `handle_device_power_transition()` | Clears provisional panel action when remote MQTT transitions online; a fresh boot/session does not display stale command state. |
| `record_panel_action()` | Stores a panel-originated dispatch as provisional current state and permanent categorized history. |
| `get_panel_action_state()` | Returns provisional current panel action safely. |
| `get_remote_command_state_received_at()` | Finds newest receive time across remote current command topics; decides whether remote truth supersedes provisional panel state. |
| `history_entry()` | Prepares one stored or received event for the history page: Danish texts, and defaults for fields the sender left out. |
| `get_device_history()` | Joins the agent's retained history and the panel's own events, newest first; a broken agent payload does not hide local events. |
| `evaluate_remote_device_status()` | Actively measures ping in the monitor, then delegates to build_device_status(); web routes never call this measurement path. |
| `build_remote_device_statuses()` | Checks source identities and server deadlines before reusing one shared prepared view. Its nested `build()` loads runtime/jobs once, snapshots MQTT once, builds all devices, and computes the next MQTT/monitor/job expiry. Web views never ping. |
| `device_mqtt_online()` | Tests current connected/fresh power=online state; confirmation workers use the same strict MQTT rule. |
| `device_mqtt_offline()` | Tests current connected/fresh power=offline state; shutdown/reboot are not confirmed merely by publish success. |
| `execute_and_record_remote_action()` | Creates panel job/history around dispatch and starts expected-state/power confirmation when relevant; web and panel-control MQTT share one path. |
| `process_panel_control_message()` | Parses panel-control JSON. Remote commands require `device_id`; explicit `target=local` requires a configured local button ID and rejects any `device_id` field. Unknown/missing remote devices never fall back to the panel host. Retained messages are rejected by the receive callback before dispatch. |
| `process_remote_jobs_message()` | Parses retained remote job snapshots, archives unseen lifecycle changes and merges matching job IDs; script exit results reach the dashboard without using panel-control. |
| `handle_boot_id_message()` | Detects changed remote boot ID, clears provisional panel command state and records boot event; service restarts with same boot ID do not look like new boots. |
| `format_duration()` | Formats seconds for uptime/transition display. |
| `monitor_device_transition()` | Persists true combined-state transitions and previous-state duration, marking unexpected offline as errors. |
| `status_monitor_loop()` | Periodically evaluates devices independent of page views, updates cache/history and HA state; ping works even when MQTT is absent. |
| `start_status_monitor()` | Starts exactly one background monitor thread per process. |
| `login()` | GET/POST login route; creates session only after credential match. |
| `logout()` | POST route that clears the web session. |
| `index()` | Renders the shell with shared cached status/job fragments and private username/flash content. |
| `device_history()` | Per-device event/history route with category/errors filtering. |
| `wol()` | POST web route starting the shared asynchronous WoL workflow. |
| `wol_cancel()` | POST route cancelling an active WoL retry/confirmation workflow. |
| `mqtt_diagnostics()` | Protected diagnostics route showing broker/subscription/expected-topic state. |
| `mqtt_button()` | POST route dispatching any configured dynamic remote button through the shared action path. |
| `local_button()` | Protected POST route calling execute_local_action(); returns a per-request JSON result or ordinary redirect/flash through action_response(). |


## `homelab-panel/modules/panel_actions.py`

`PanelActionManager` owns action mechanics that previously made `app.py` large. It receives configuration/state callbacks from the app instead of duplicating persistence, history, status evaluation, or config globals.

| Method | What / why |
|---|---|
| `PanelActionManager.__init__()` | Stores dynamic config/callback providers and creates private WoL/power-confirmation locks/state; dependency injection keeps the module reusable and avoids circular imports. |
| `PanelActionManager.send_wol()` | Builds the fixed `wakeonlan -i BROADCAST MAC` argv and uses the app's bounded `run_command()` callback; no shell text is accepted. |
| `PanelActionManager.configured_job_timeout_seconds()` | Resolves and validates the optional positive `job_timeout_seconds` on one configured remote button; app display logic and power-confirmation workers reuse the same interpretation instead of duplicating timeout parsing. |
| `PanelActionManager.run_local_script()` | Enforces direct filename, scripts-directory containment, file existence and executable permission before invoking the app command runner; preserves local path-traversal safety in one implementation. |
| `PanelActionManager.execute_local_action()` | Resolves only configured `LOCAL_SERVER.buttons` IDs and calls the injected app-level script runner; web/HA/MQTT clients still cannot provide a script path. |
| `PanelActionManager.wol_job_active()` | Checks the manager-owned WoL job registry under lock; used by UI/state publishing and duplicate-start prevention. |
| `PanelActionManager._finish_wol_job()` | Finalizes WoL expected state, panel job, history and active marker through injected app persistence callbacks; all terminal outcomes share one path. |
| `PanelActionManager._wol_worker()` | Performs retryable WoL sends, bounded ping confirmation and optional fresh MQTT-online confirmation asynchronously; records attempts/results through app callbacks. |
| `PanelActionManager.start_wol_job()` | Validates configured WoL settings, rejects duplicate active jobs, creates cancellation state and starts `_wol_worker()`. |
| `PanelActionManager.cancel_wol_job()` | Signals an active WoL job and records the request; it cannot create or cancel arbitrary commands. |
| `PanelActionManager.cancel_power_confirmation()` | Signals the current shutdown/reboot confirmation event for one device. |
| `PanelActionManager.power_confirmation_worker()` | Confirms shutdown by ping+MQTT offline and reboot by offline-then-ping+MQTT-online. A button lifecycle timeout overrides the device's confirmation time; expiry records `timed_out`/warning rather than falsely classifying an unconfirmed action as `failure`. |
| `PanelActionManager.execute_remote_action()` | Resolves only current WoL/cancel-WoL IDs or a configured remote button and publishes the required JSON `command`/`job_id`/`source` envelope with `sent_at` through `shared_modules/mqtt.py`, never retained. |

## `homelab-panel/modules/panel_home_assistant.py`

`HomeAssistantIntegration` contains only MQTT Discovery/state formatting and publication. It receives current configs/devices/cache/jobs/WoL state via callbacks, so it does not own panel state or command execution.

| Method | What / why |
|---|---|
| `HomeAssistantIntegration.__init__()` | Stores dynamic providers/callbacks for configs, devices, MQTT publication, status cache, jobs and WoL state; keeps HA logic independent of Flask globals. |
| `HomeAssistantIntegration.enabled()` | Returns the current `HOME_ASSISTANT_CONFIG.enabled` feature gate. |
| `HomeAssistantIntegration.state_topic()` | Builds the per-device state topic from the configured state prefix. |
| `HomeAssistantIntegration.device_block()` | Builds stable HA device-registry metadata from the required current remote `title`. |
| `HomeAssistantIntegration.publish_button()` | Publishes one configured MQTT button discovery document with non-retained command semantics and configurable retained discovery. |
| `HomeAssistantIntegration.publish_discovery()` | Publishes remote sensors, WoL/cancel controls, all configured remote buttons, and local buttons using required `LOCAL_SERVER["name"]`; all remote control payloads include explicit `target="remote"`. |
| `HomeAssistantIntegration.publish_snapshot()` | Publishes panel availability, discovery and cached states on broker connect/HA birth without performing ping I/O in the callback. |
| `HomeAssistantIntegration.publish_state()` | Publishes retained per-device combined status, ping/MQTT, uptime, command, expected state, latest job and WoL-active JSON. |

## `homelab-panel/modules/panel_mqtt.py`

`PanelMqttRuntime` owns only panel-specific MQTT topic selection, cache, diagnostics, routing, HA birth handling, and panel event hooks. It never constructs a Paho client or performs broker transport directly; those mechanics live in root `shared_modules/mqtt.py`.

| Method | What / why |
|---|---|
| `PanelMqttRuntime.__init__()` | Stores dynamic panel providers/callbacks plus panel receive cache, subscription set and diagnostics metadata. The actual long-running transport object is created lazily from the shared module. |
| `PanelMqttRuntime.set_state()` | Stores payload/receive metadata under lock, increments source revision and returns the previous payload; incoming updates invalidate prepared dashboard state. |
| `PanelMqttRuntime.set_connected()` | Stores broker connectivity plus connect/disconnect timestamps/reason for current panel status evaluation and diagnostics. |
| `PanelMqttRuntime.get_state()` | Returns an isolated copy of one cached topic record. |
| `PanelMqttRuntime.get_payload_and_age()` | Resolves a live topic or batch snapshot with optional shared time; clamps negative ages after clock rewinds and preserves integer-second TTL evaluation. |
| `PanelMqttRuntime.snapshot()` | Copies receive metadata once under lock for a consistent prepared rebuild; immutable payload strings are shared. |
| `PanelMqttRuntime.publish_direct()` | Sends HA/telemetry through the shared long-running `MqttClient.publish()` path; no Paho publish handling is duplicated here. |
| `PanelMqttRuntime.subscription_topics()` | Builds the panel-specific topic set from the explicit current status-topic keys, panel control topic and optional HA birth topic; shared `MqttClient` performs subscribe calls. |
| `PanelMqttRuntime.build_diagnostics()` | Builds `/mqtt-diagnostics` rows from panel cache/subscription metadata and expected device topics. |
| `PanelMqttRuntime._connected()` | Runs only panel work after the shared client has connected/subscribed: update diagnostics, publish HA snapshot and record connect/reconnect history. |
| `PanelMqttRuntime._disconnected()` | Runs only panel disconnect work: update diagnostics and append per-device broker-disconnect history. |
| `PanelMqttRuntime._message()` | Handles the shared decoded callback shape `(topic, payload, retain, qos)`: cache, retained-control rejection, worker dispatch, HA birth, status/jobs/boot routing. Full telemetry prints only when optional `log_payloads` is True; error, connection and action logs remain independent. |
| `PanelMqttRuntime._ensure_transport()` | Creates one shared `MqttClient` with current panel settings, subscriptions, callbacks, reconnect policy and optional HA Last Will. |
| `PanelMqttRuntime.start()` | Starts the panel monitor and the shared client in asynchronous-threaded reconnect mode. |

## Flask routes

- `GET/POST /login` → `login()` — only public application route when optional session auth is enabled.
- `POST /logout` → `logout()` — clears authenticated session.
- `GET /` → `index()` — dashboard shell, cached cards and private session fields.
- `GET /api/dashboard` → `dashboard_updates()` — incremental JSON with since/instance cursors; never consumes flashes.
- `GET /history/<device_id>` → `device_history()` — merged event journal with filters.
- `POST /wol/<device_id>` → `wol()` — starts async WoL retry/confirmation.
- `POST /wol-cancel/<device_id>` → `wol_cancel()` — cancels active WoL job.
- `POST /mqtt/<device_id>/<button_id>` → `mqtt_button()` — dispatches configured dynamic button only.
- `GET /mqtt-diagnostics` → `mqtt_diagnostics()` — broker/subscription/expected-topic troubleshooting page.
- `POST /local/<button_id>` → `local_button()` — runs configured local script only.

## Panel templates

- `templates/index.html` — combined ping+MQTT status, expected state, current command fields, parallel job dashboard, WoL/cancel, all dynamic MQTT buttons, local controls and diagnostics link; browser confirmations resolve optional `$TITLE` and use JSON-safe JavaScript string encoding.
- `templates/_device_status.html` — escaped shared device/status fields and optional WoL cancel form; no session or flash data.
- `templates/_device_jobs.html` — escaped shared job list items with stable job IDs for scroll anchoring.
- `templates/history.html` — filtered event timeline plus separate Command/Result/Message history views.
- `templates/mqtt_diagnostics.html` — broker, subscription and per-device expected-topic diagnostics.
- `templates/login.html` — minimal username/password session login page.

## `homelab-control/homelab_control_command_listener.py`

| Function | What / why |
|---|---|
| `timestamp_now()` | Returns millisecond ISO timestamps so fast queued/running transitions remain distinguishable. |
| `normalize_command_spec()` | Validates one current command object and normalizes its script/label/category/timeout fields; non-object command specs are rejected. |
| `resolve_script_path()` | Resolves only allow-listed filenames; bundled power scripts come from root `scripts/`, custom filenames keep project-root lookup. MQTT never supplies an arbitrary path. |
| `load_jobs_unlocked()` | Loads persisted remote jobs with malformed-file fallback. |
| `save_jobs_unlocked()` | Caps and atomically writes the remote jobs snapshot. |
| `update_job()` | Creates/updates one remote job under lock. |
| `get_jobs_snapshot()` | Returns a safe copy of current job records for publication. |
| `publish_jobs()` | Publishes retained job JSON via the same shared `MqttClient.publish()` API used elsewhere. |
| `recover_interrupted_jobs()` | Marks leftover active jobs failed on service restart so stale work never stays active forever. |
| `clean_output()` | Combines/caps script stdout/stderr for bounded diagnostics. |
| `run_job()` | Executes one allow-listed script under timeout/semaphore and records running/success/failure/runtime; an actual subprocess execution deadline records the distinct terminal `timed_out` state. |
| `clean_job_id()` | Keeps only letters, digits, `-` and `_`, at most 64 characters. |
| `queue_command()` | Validates command mapping, creates the queued job and starts a daemon worker so MQTT receive never blocks. |
| `parse_control_payload()` | Accepts only the current JSON object containing nonempty `command`, `job_id`, and `source`; plain strings or partial envelopes are rejected. |
| `on_connect()` | Component-only post-connect hook: logs the already-shared subscription and republishes retained jobs. |
| `on_message()` | Receives the common decoded `(topic, payload, retain, qos)` callback from `MqttClient` and queues only configured command IDs. A retained message goes to `report_retained()` and never runs. |
| `report_retained()` | Logs a refused retained command with its source, time and any earlier delivery; adds it once to the shared history and publishes that for the panel. A storage error does not stop the listener. |
| `main()` | Creates the shared `MqttClient` with the control subscription/callbacks and runs it in blocking `forever` mode; all job/script behavior stays local to this component. |

### Remote command protocol

`control_power` accepts only JSON such as `{"command":"run_watchtower","job_id":"abc123","source":"Homelab Panel","sent_at":"2027-01-01T12:00:00+01:00"}`. The first three fields are required; `sent_at` only explains a retained command. `command` is looked up in `config.json -> commands`, and received text is never executed as shell code.

## `homelab-control/homelab_control_status_indicator.py`

| Function | What / why |
|---|---|
| `ensure_dirs()` | Creates the remote runtime state directory before status-file/history writes. |
| `read_text_file()` | Reads state text with a safe default. |
| `write_text_file()` | Atomically writes state text so sync loops never observe partial data. |
| `read_action()` | Reads current action with `idle` fallback. |
| `write_action()` | Writes current action atomically. |
| `get_uptime_seconds()` | Reads Linux `/proc/uptime` for retained uptime telemetry. |
| `get_current_boot_id()` | Reads Linux boot UUID to distinguish reboot from service restart. |
| `get_boot_time_epoch()` | Computes approximate boot epoch from uptime. |
| `get_boot_time_iso()` | Formats boot epoch for MQTT/UI metadata. |
| `load_history()` | Loads remote history with malformed-file fallback. |
| `save_history()` | Caps and atomically writes remote history. |
| `append_history_record()` | Appends one current event record and saves the capped history. |
| `clear_current_command_status()` | Clears current command/result/message after a real new boot. |
| `is_new_machine_boot()` | Compares the saved boot ID with the current Linux boot ID; first run or a same-boot service restart does not trigger cleanup. |
| `append_boot_history()` | Adds a categorized boot event with boot ID/time. |
| `initialize_boot_state()` | On a detected new Linux boot, clears current command fields, resets action to idle and appends a boot event; always stores the current boot ID. |
| `publish()` | Component convenience wrapper around the shared long-running `MqttClient.publish()` method. |
| `publish_history()` | Publishes the complete retained remote history JSON. |
| `publish_command_status()` | Publishes current command/result/message/timestamp topics. |
| `on_connect()` | Component-only post-connect hook that publishes online/action/hostname/uptime/boot/current status/history after the shared client connects. |
| `uptime_loop()` | Periodically republishes online and uptime. |
| `action_sync_loop()` | Republishes action only when the local action file changes. |
| `command_status_sync_loop()` | Republishes command fields only when local state changes. |
| `main()` | Initializes boot state, creates the shared `MqttClient` with LWT, starts threaded networking plus local sync loops/signals, publishes offline on clean exit and calls shared `.stop()`. |
| `handle_signal()` *(nested in `main`)* | Sets the shared stop event for SIGTERM/SIGINT so shutdown follows the clean offline/disconnect path. |

## Shell functions

| Function | What / why |
|---|---|
| `power_script_cli()` | Handles the four power scripts’ help/version using root `VERSION`, or rejects unsupported arguments with exit 2; called before config/privilege/state/power work. |
| `load_control_status()` | Loads the agent shell integration only for root with an active config, after CLI inspection; normal power/status behavior stays centralized. |
| `run_shutdown_command()` | Runs shutdown directly as root or through sudo otherwise; shared scripts work for remote agent and local panel. |
| `json_get()` | Reads required dotted JSON config key with Python parser. |
| `ensure_dirs()` | Creates remote state/log directories. |
| `timestamp_now()` | Returns local ISO command timestamp. |
| `mqtt_pub()` | Invokes the shared Paho CLI with the config path, exact payload on stdin, QoS 1 and retention; empty topics remain no-ops, success output is suppressed, and failure status reaches the calling script. |
| `write_action()` | Writes current action file used by status service. |
| `append_command_history()` | File-locks, appends categorized command event and atomically saves capped history. |
| `history_payload()` | Serializes remote history to compact JSON. |
| `publish_history()` | Publishes retained history when a history topic exists. |
| `write_command_status()` | Updates current command files/log, immediately archives every intermediate event, and publishes MQTT fields/history. |
| `set_idle()` | Sets/publishes idle action. |
| `set_shutdown_pending()` | Sets/publishes shutdown_pending action. |
| `set_reboot_pending()` | Sets/publishes reboot_pending action. |

## `scripts/` shared power scripts

- `scripts/shutdown_delay.sh` — sets shutdown pending/current history, calls `shutdown -h +1`, then records success/failure.
- `scripts/shutdown_cancel.sh` — calls `shutdown -c`, restores idle, and records success/failure.
- `scripts/reboot_delay.sh` — sets reboot pending/current history, calls `shutdown -r +1`, then records success/failure.
- `scripts/reboot_cancel.sh` — calls `shutdown -c`, restores idle, and records success/failure.
- `scripts/homelab_action_common.sh` — resolves `SCRIPT_DIR`, then the parent project root, optionally loads `homelab-control/modules/homelab_control_lib.sh` when run as root and `homelab-control/configs/config.json` exists, and selects root-vs-sudo shutdown execution.

## Component-local folders

- `homelab-panel/configs/__init__.py` — marks the panel configuration directory as an explicit Python package. The active `config.py` and `devices.py` are imported from here, so `app.py` remains directly executable without another service or a special working directory.
- `homelab-panel/modules/__init__.py` — marks the panel implementation directory as an explicit Python package. The entry point imports `modules.panel_actions`, `modules.panel_home_assistant`, and `modules.panel_mqtt`; the modules are libraries, not standalone services.
- `homelab-control/modules/homelab_control_lib.sh` — reusable remote-agent shell module for config access, status/history writes, and retained MQTT telemetry. It derives the agent root from its own location after moving under `modules/`.
- `homelab-control/configs/` — owns the remote agent JSON config/example. Both Python entry points and the shell module resolve `configs/config.json` relative to the agent directory, so they do not depend on the current working directory.

## Configuration files

- `homelab-panel/configs/config.example.py` — all panel/MQTT/auth/Home Assistant/monitor/history/job options. Active `config.py` is local-only and ignored.
- `homelab-panel/configs/devices.example.py` — device capabilities, WoL retry, status topics, expected-state defaults, confirmation, dynamic command buttons, and the separate local Home Assistant device `name`; non-empty example confirmation strings use `$TITLE` by default so prompts follow the configured title. Active `devices.py` is local-only and ignored.
- `homelab-control/configs/config.example.json` — remote broker/client/topics/timing and strict command-to-script allow-list. Active `config.json` is local-only and ignored.

## Repository hygiene / `.gitignore`

- Active `homelab-panel/configs/config.py`, `homelab-panel/configs/devices.py`, and `homelab-control/configs/config.json` are ignored while the examples and package markers remain tracked.
- Runtime `homelab-panel/state/`, `homelab-control/state/`, and `homelab-control/logs/` remain ignored.
- `.venv/`, `__pycache__/`, `*.pyc`, `*.pyo`, and macOS `.DS_Store` are ignored.
- `scripts/` is intentionally **not** ignored because the shared shutdown/reboot helpers are project source.

## Runtime files

- `homelab-panel/state/panel_action_history.json` — persistent per-device panel event journal.
- `homelab-panel/state/device_runtime_state.json` — expected state, transition/boot metadata.
- `homelab-panel/state/panel_jobs.json` — bounded panel-side job/confirmation records.
- `homelab-control/state/history.json` — remote command/boot history.
- `homelab-control/state/jobs.json` — bounded remote job lifecycle snapshot.
- other `homelab-control/state/*` files — current action, command/result/message/update and boot ID. Runtime state/logs are ignored and excluded from releases.

## Systemd units

All three included units are deployment examples for a project in `/opt/homelab-panel`; their `User`, `Group`, `WorkingDirectory`, and `ExecStart` values must match the host installation. The two remote services intentionally run as root because power scripts require system shutdown privileges.

## Safety model

- Web/session protection is global when enabled.
- MQTT control executes only device/button IDs configured in `homelab-panel/configs/devices.py`.
- Remote Homelab Control independently allow-lists command IDs in `homelab-control/configs/config.json`; bundled power scripts resolve from `PROJECT_ROOT/scripts`, while custom direct filenames resolve from `PROJECT_ROOT`.
- Local panel power-script lookup rejects traversal/nested names, and the remote listener keeps strict direct-filename handling for its configured jobs.
- Retained panel-control messages are never executed, including the explicit local target. HA button discovery sets command `retain=False`, and remote forwarding never retains.
- Local HA commands reuse the webpage runner and its privilege/path checks; local buttons affect the panel host. Browser confirmation prompts do not transfer to HA.
- The remote command listener runs no retained command; it warns in its log and in the history.
- MQTT publish success means only “sent”. Agent script results and panel power-confirmation workers can both update the matching panel job; a script exit code by itself does not prove physical power completion.


## Home Assistant discovery and commands

- `HOME_ASSISTANT_CONFIG.enabled` keeps discovery optional, with default `False`.
- `status_topic` is explicitly configured (the example uses `homeassistant/status`); an empty string disables the birth subscription. `status_online_payload` is also an explicit current key (example `online`).
- On broker connect or HA birth, `HomeAssistantIntegration.publish_snapshot()` publishes discovery, online availability and cached sensor state. Subsequent monitor passes publish fresh state.
- Remote discovery topics remain `<discovery_prefix>/button/homelab_panel_<device_id>/<button_id>/config`; Wake uses the existing `wake` ID. Local buttons use `<discovery_prefix>/button/homelab_local_panel/<button_id>/config` to avoid a remote device called `local` colliding with the host.
- Remote `payload_press` is `{"target":"remote","device_id":"...","command":"..."}`. Local `payload_press` is `{"target":"local","command":"..."}`. Both go to the panel control topic and select configured IDs rather than executable text.
- HA button labels come from the same `label` fields as web buttons. Local grouping requires `LOCAL_SERVER.name` as the Home Assistant device name, keeping the webpage section heading (`title`) separate from HA identity. Cancel-WoL stays registered in HA and refuses cancellation without an active job.
- Navigation/history filters/login/logout do not represent device actions and have no HA button entities.
- Discovery creates entities, not custom dashboard cards. Python configuration is loaded at startup; adding/editing buttons requires a panel restart. Removing a config entry prevents its execution but does not automatically delete a retained discovery document.

## Shared in-memory caches

| Class / method | What / why |
|---|---|
| `PanelJsonCache.__init__()` | Validates enabled/max_files/max_bytes, then creates a lock, LRU file dictionary and combined source-byte counter; bounds retained JSON. Keys left out use the documented defaults. |
| `PanelJsonCache.version()` | Returns device/inode/mtime/ctime/size, or None when missing, without loading/copying cached data; prepared requests detect external edits with one check per source. |
| `PanelJsonCache.load()` | Checks file signatures, reuses an isolated cached copy or decodes the opened file. Compares fstat before/after, bypasses disabled/oversized/unstable reads, evicts LRU entries to enforce count and source-byte limits, and releases entries on parse/read failure. Bypassed objects are private and need no extra copy; disk contents are never evicted. |
| `PanelJobsCache.__init__()` | Creates one lock and current source/result entry per configured device. |
| `PanelJobsCache.merge()` | Merges/de-duplicates/sorts panel and remote job sources only when content changes; returns isolated copies before time-dependent timeout evaluation. |
| `PanelDashboardCache.__init__()` | Creates separate prepare/render locks, one prepared view, process-instance/revision state and bounded per-device row caches. |
| `PanelDashboardCache.snapshot()` | Synchronizes changed sources once, returns status/job revision deltas and only each browser’s requested prefix, and keeps all private session content outside the cache. |

## Browser functions and callbacks in `static/dashboard.js`

| Function / callback | What / why |
|---|---|
| `fitFiveJobs()` | Measures current first-five-job height after updates and width changes. |
| `updateJobs()` | Replaces only job items while preserving the list element, focus and scroll anchor. |
| `updateStatus()` | Replaces only one changed status card; preserves focused action and pending button state. |
| `loginRequired()` | Returns to login when the API or action response reports session expiry (401). |
| `poll()` | Serializes global polls and pending older-job reads with one in-flight request; carries loaded counts, preserves the global cursor after one-device responses, handles timeout/retry and pauses while hidden. |
| `showMessage()` | Displays a result only in the initiating browser using textContent. |
| Submit callback | Respects cancelled inline confirmation, disables pending actions, POSTs once, shows private result and polls; never retries a command. |
| Visibility callback | Pauses hidden-tab polling and refreshes immediately when visible again. |
| ResizeObserver / resize callback | Recalculates job-list height on width changes. |
| Form `confirm(...)` handlers | Preserve configured confirmation before web actions; not used by HA MQTT presses. |

## External commands and shared Python helpers

| Command / block | What / why |
|---|---|
| `python3 app.py` | Starts one Waitress process with validated WEB_SERVER_CONFIG (two request threads by default) plus panel MQTT/status workers with no arguments; help/version exit before startup. |
| `python3 homelab_control_command_listener.py` | Loads the agent allow-list and runs the MQTT command listener. |
| `python3 homelab_control_status_indicator.py` | Starts Linux availability/boot/uptime/current-status publication; Linux `/proc` supplies uptime and boot identity. |
| `python3 shared_modules/mqtt.py --config PATH --topic TOPIC --qos 1 --retain` | Publishes the stdin payload as retained telemetry through Paho. The same CLI without `--retain` can send commands. The JSON config supplies credentials without placing them in argv. |
| `wakeonlan -i BROADCAST MAC` | Sends a magic packet to the configured broadcast destination. |
| `ping -c 1 -W TIMEOUT HOST` | Gets one bounded reachability sample: `-c 1` sends one probe and `-W` uses seconds on Linux or milliseconds on macOS; the caller also applies a three-second process timeout. |
| `shutdown -h +1`, `shutdown -r +1`, `shutdown -c` | `-h` schedules shutdown/halt, `-r` schedules reboot, `+1` is one minute, and `-c` cancels either operation. The shared helper uses `sudo` only for non-root execution. |
| `shared_modules/control_helpers.py::json_get` | Parses required dotted JSON keys rather than evaluating shell text; missing required configuration fails immediately under `set -e`. |
| `shared_modules/control_helpers.py::load_history`, `append_history` | Read the event file; lock it, classify the command, append/cap history and replace the file atomically. The listener passes its own event type and severity for a retained command. |
| `shared_modules/commands.py::command_details`, `retained_warning` | Read and clean the untrusted sender, job and time of a retained command, and write the warning that both components log. |
| `shared_modules/control_helpers.py::history_payload` | Produces compact JSON for retained history publication, with malformed/missing-file fallback. |
| `systemctl daemon-reload`, `enable --now`, `restart`, `status` | Reload unit definitions, enable/start services, reload app configuration, or inspect service state. |
| `journalctl -u UNIT -f` | Restricts log output to one unit and follows new messages. |
| `python3 -B -m unittest discover -s tests -v` | Runs the offline regression checks without writing bytecode; verbose discovery selects the included test directory. |

### `shared_modules/mqtt.py` CLI flags

The shared publisher has publishing options plus help/version. The three service entry points reuse `shared_modules/cli.py` for help/version before private configuration or runtime imports. The four power scripts reuse `power_script_cli()` before `load_control_status()`. Runtime settings remain in the configuration examples.

| Flag | What it does / why it exists |
|---|---|
| `-h`, `--help` | Lets an operator inspect the complete publisher interface without reading stdin/config or contacting MQTT. |
| `--version` | Prints the program name and packaged root `VERSION`, then exits before reading publishing inputs. |
| `--config PATH` | Selects normal CLI mode and reads the required top-level `mqtt` object from JSON. Broker credentials therefore remain in the config file instead of argv. |
| `--request-stdin` | Internal mutually exclusive worker mode used by `publish_message()`. The entire request arrives as JSON on stdin and the worker emits `[success, message]`, allowing the parent to impose a hard process timeout. |
| `--topic TOPIC` | Selects the exact publication destination in normal mode. `_publish_once()` rejects empty names and MQTT `+` / `#` wildcard publication topics before connecting. |
| `--qos {0,1,2}` | Selects protocol delivery QoS; normal CLI default is `1`. Python production callers pass QoS explicitly instead of relying on this CLI default. |
| `--retain` | Enables retained publication; default is off. It is used by retained telemetry helpers. A command to the config's `topics.control_power` is refused; an empty payload clears the topic. |
| `--timeout SECONDS` | Sets the positive finite end-to-end publication deadline, default `20` seconds, including worker startup, DNS, connect, publish and acknowledgement. Decimal seconds are accepted. |

The parser help includes the normal stdin contract, a retained-telemetry example, and the command-retain safety warning so the executable itself remains self-describing even when README.md is not open.

### Shell plumbing and service commands

| Command / construct | What / why |
|---|---|
| `set -euo pipefail` | Exits on unhandled command failures (`-e`), unset variables (`-u`), or failing pipeline members (`pipefail`); avoids continuing after setup/status errors. Commands tested by `if` use explicit success/failure branches. |
| `cd --`, `dirname --`, `pwd`, `${BASH_SOURCE[0]}` | Find the helper's own directory and project root independently of the caller's working directory. `--` ends option parsing. |
| `source FILE` | Loads the shared helper into the current shell so the action scripts reuse its functions and config. |
| `id -u` | Reads the numeric effective user ID; UID 0 selects direct shutdown and optional agent status integration. |
| `sudo shutdown ...` | Runs the configured power operation with elevated privileges when the caller is not root. |
| `mkdir -p DIR` | Creates state/log directories, including parents, and tolerates existing directories. |
| `date '+%Y-%m-%dT%H:%M:%S'` | Produces local ISO-style timestamps so command logs and history use the same format. |
| `python3 - ARG... <<'PY'` | Runs Python from standard input and passes data as positional arguments. The quoted heredoc delimiter prevents shell expansion of Python source. |
| `printf`, `echo`, `>`, `>>`, `>&2` | Write current fields, append logs, and print results/errors. `>` replaces a file, `>>` appends, and `>&2` sends diagnostics to stderr. |
| `exit 1` | Reports an unsuccessful power action so the listener records job failure. |
| `apt update`, `apt install ...` | Refresh package metadata and install the documented runtime tools on Debian/Ubuntu. |
| `cp SOURCE DEST`, `chmod +x FILE` | Create editable active configs/install service units and make scripts executable. `+x` adds execute permission. |
| `python3 -c CODE` | Runs the documented session-secret generator without starting the application. |
| Unit `After` / `Wants` | Order startup after and request `network-online.target`; this does not prove that the MQTT broker is reachable. |
| Unit `User` / `Group`, `WorkingDirectory`, `ExecStart` | Select service identity, working directory, and Python entry point; deployment paths must match the complete installed tree. |
| Unit `Restart`, `RestartSec`, `WantedBy` | Select restart policy/delay and boot target; the panel restarts on failure, while both agent units restart on any exit. |

The README's **Command flag reference** documents the values, units, and examples for operator-facing commands. All eight operator entry points support safe `-h`/`--help` and `--version`. Service programs reject unknown arguments before configuration/import startup. Power scripts reject unsupported/extra arguments before privilege checks or agent setup; running with no arguments performs the power operation. Shell libraries are sourced helpers.

## `tests/test_home_assistant.py`

`HomeAssistantTests` loads the real entry point through `load_panel()` from `tests/support.py`, with example configuration, temporary runtime files, captured HA publication, and blocked background/external I/O.

| Function / method | What / why |
|---|---|
| `setUp()` | Gives each test fresh runtime paths, a Flask client, current HA enabled/connected state, publication capture, and a subprocess blocker. |
| `capture()` (nested) | Records HA publication arguments instead of opening a broker connection. |
| `button_configs()` | Extracts captured HA button discovery JSON for concise payload/device assertions. |
| `test_every_web_action_is_discovered_with_current_envelope()` | Verifies all example remote/WoL/local actions and that remote HA payloads explicitly use `target="remote"`. |
| `test_custom_buttons_and_namespaces_dispatch_without_component_coupling()` | Adds config-only local/remote buttons, verifies separate HA namespaces, and checks current panel dispatch without either component importing the other. |
| `test_discovery_respects_enabled_connection_and_control_topic()` | Verifies HA feature/broker gates and that buttons are omitted when the panel command topic is empty. |
| `test_web_and_mqtt_local_buttons_use_same_allow_listed_script()` | Verifies web and panel MQTT both resolve a local button ID to the same configured script and ignore an injected `script` field. |
| `test_web_login_is_the_only_web_access_gate()` | Confirms session login protects action routes and a query `token` parameter has no access-control role. |
| `test_retained_panel_control_is_rejected()` | Verifies retained local/remote panel-control messages never start execution workers. |
| `test_live_panel_control_requires_explicit_target_and_dispatches_worker()` | Verifies fresh explicit-target envelopes are dispatched and target-less remote envelopes are rejected. |
| `test_local_script_path_guards_are_preserved()` | Checks traversal, absolute paths, symlink escapes, missing files and non-executable files without running a command. |
| `test_home_assistant_birth_republishes_discovery_and_cached_state()` | Verifies the configured HA birth payload republishes discovery/availability/cached state without ping I/O. |
| `test_birth_topic_customization_and_disable_are_current_config()` | Verifies explicit custom HA status topic/payload and empty-topic opt-out. |
| `test_confirmation_title_placeholder_resolves_and_is_js_safe()` | Verifies `$TITLE` replacement and JSON-safe browser rendering for quoted titles. |
| `test_job_lifecycle_timeout_is_optional_distinct_and_non_active()` | Verifies configured 60-second shutdown/reboot lifecycle timeouts, visible remaining time, non-mutating `timed_out` conversion, optional/no-timeout behavior, and protection of already-terminal success. |
| `test_combined_jobs_and_power_confirmation_use_timed_out_state()` | Verifies combined dashboard jobs expire to non-active `timed_out` and the shutdown/reboot confirmation worker uses the same distinct timeout result rather than failure. |
| `test_webpages_render()` | Exercises dashboard, history, diagnostics and login rendering under isolated I/O. |

## `shared_modules/mqtt.py`

This is the **only generic MQTT implementation** in production. Both `homelab-panel` and `homelab-control` use the same long-running `MqttClient` API; the same file also implements the bounded one-shot publisher and standalone CLI. No component imports Paho directly.

| Function / method | What / why |
|---|---|
| `MqttClient.__init__()` | Stores common broker settings, optional client ID/LWT/subscription provider/component callbacks and reconnect policy without knowing panel/control behavior. |
| `MqttClient._build_client()` | The single Paho client-construction path: MQTT 3.1.1, auth, LWT, reconnect delay and shared callbacks. It requests callback API v2 when Paho exposes `CallbackAPIVersion` and omits that v2-only constructor keyword for Paho 1.x. |
| `MqttClient._subscription_items()` | Resolves the current static/callable iterable of `(topic, qos)` pairs into unique sorted subscriptions; obsolete string-only subscription entries are not accepted. |
| `MqttClient._handle_connect()` | Shared connect callback accepts both Paho 1.x's four-argument callback and Paho 2.x VERSION2's properties argument, then normalizes success/subscription handling for components. |
| `MqttClient._handle_disconnect()` | Shared disconnect callback normalizes Paho 1.x `(rc)` and Paho 2.x VERSION2 `(flags, reason_code, properties)` shapes before clearing connection state and passing reason text to the component hook. |
| `MqttClient._handle_message()` | Decodes Paho bytes once and invokes every component with the same `(topic, payload, retain, qos)` shape. |
| `MqttClient.start()` | Starts one current long-running mode: blocking `forever`, background `thread`, or reconnecting `async_thread`; broker/port/keepalive come from component settings. |
| `MqttClient.publish()` | Common publish path for long-running clients, including Paho immediate status and a bounded `is_published()` completion wait that works across the supported Paho 1.x/2.x APIs without relying on version-specific `wait_for_publish()` signatures. |
| `MqttClient.stop()` | Stops threaded loops when used and disconnects safely. |
| `_publish_once()` | Performs one no-reconnect/no-retry send with input validation, deadline handling and hard socket shutdown when delivery becomes uncertain. |
| `on_connect()` *(nested in `_publish_once`)* | Captures CONNACK for the bounded publisher and accepts both Paho 1.x and Paho 2.x callback argument counts without exposing a component callback. |
| `network_step()` *(nested in `_publish_once`)* | Advances the disposable Paho loop only within the remaining deadline. |
| `publish_message()` | Runs `_publish_once()` in a child invocation of this same module so DNS/connect/send are bounded by a hard parent timeout and credentials/payload remain off argv. |
| `cli_main()` | Implements the standalone `shared_modules/mqtt.py` CLI. It defines every flag, value metavariable, default/safety help text, the normal stdin example, normal config/topic validation, the internal JSON worker path, and exit-status mapping. |

`shared_modules/cli.py` also provides generic CLI inspection/version reporting. `shared_modules/` intentionally contains no panel history/HA/actions and no control jobs/status logic. Those are application responsibilities rather than reusable transport.

## `tests/test_mqtt_publish.py`

| Function / method | What / why |
|---|---|
| `PublisherTests.client()` | Builds a controllable Paho test double with chosen CONNACK and acknowledgement behavior. |
| `test_settings_payload_qos_and_retention_are_preserved()` | Verifies auth/port/exact payload/QoS 0-2/retain and no reconnect/background loop for one-shot sends. |
| `connect_once()` *(nested in `PublisherTests.client`)* | Delivers the configured fake CONNACK from the client builder without adding a separate reusable test API. |
| `test_unauthenticated_publish_uses_explicit_nonretained_command_settings()` | Verifies optional broker authentication while using the same explicit command QoS/retain values supplied by current production callers. |
| `test_refused_connection_never_publishes()` | Ensures a rejected broker connection sends no command. |
| `test_connect_exception_and_publish_error_fail()` | Propagates socket and Paho publish failures. |
| `test_timeout_closes_socket_before_disconnect_without_retry()` | Verifies uncertain one-shot delivery closes hard and is never retried. |
| `test_invalid_inputs_fail_before_connecting()` | Rejects invalid topic/QoS/deadline before client construction. |
| `test_shared_long_running_client_api()` | Exercises the one shared long-running client path, including current Paho 2.x callback API v2 when available, MQTT 3.1.1 construction, auth/LWT, subscriptions, decoded callbacks, publish, and disconnect behavior used by both components. |
| `test_paho_v1_constructor_and_callback_shapes_are_supported()` | Simulates Paho 1.x with no `CallbackAPIVersion`, verifies the constructor omits the unsupported keyword, and exercises the Paho 1.x connect/disconnect callback signatures. |
| `test_paho_v1_one_shot_connect_callback_is_supported()` | Simulates the Paho 1.x four-argument CONNACK callback in the disposable publisher so Paho 1.x support covers both long-running and one-shot clients. |
| `test_parent_bounds_worker_and_keeps_credentials_off_argv()` | Verifies the hard parent timeout and stdin-only request carrying credentials/payload. |
| `test_panel_actions_reuse_shared_publisher_and_current_json_envelope()` | Verifies panel remote actions call shared `publish_message()` with current `command`/`job_id`/`source` JSON. |
| `test_cli_reads_credentials_from_config_and_payload_from_stdin()` | Verifies CLI config/payload handling and publication exit status. |
| `test_cli_help_and_config_errors()` | Verifies safe help lists every supported publisher flag plus stdin/retain safety guidance, then verifies missing-config failure without network work. |
| `test_shell_bridge_payload_and_failure_exit()` | Executes the actual shell library with a shim to verify exact stdin/argv and failure propagation to shell callers. |
| `WireTests.read_packet()` | Reads one MQTT packet including its variable-length remaining-length field. |
| `read_string()` | Decodes one MQTT length-prefixed byte string. |
| `exchange()` | Runs a bounded localhost MQTT peer around the production one-shot publisher. |
| `serve()` (nested in `exchange`) | Implements the tiny local CONNECT/PUBLISH acknowledgement peer for wire assertions. |
| `test_real_paho_qos_zero_one_two_and_retention()` | Verifies real Paho wire behavior for auth, exact bytes, retain and QoS 0/1/2. |
| `test_real_paho_rejected_connection_sends_no_command()` | Verifies rejected real CONNACK sends no PUBLISH. |
| `test_real_paho_missing_ack_times_out_and_closes()` | Verifies missing acknowledgement causes bounded uncertain-delivery failure and closure. |

## Release support files

- `VERSION` contains the current three-part version.
- `VERSIONING.md` records the version policy and each release's actual changes.

## Dashboard regression checks

`tests/test_dashboard.py` uses `load_panel()` with isolated temporary state, a fixed clock and a ping guard.

| Function | What / why |
|---|---|
| `DashboardTests.setUp()` | Loads isolated app/state, holds time constant and fails any request-time ping. |
| `DashboardTests.poll()` | Requests JSON with the optional prior revision/instance for a selected session. |
| `DashboardTests.seed_ping()` | Supplies monitor measurements without network I/O. |
| `test_startup_and_expired_cache_never_ping_and_show_unknown()` | Checks absent/stale cache behavior and no full-page refresh. |
| `test_unchanged_requests_reuse_fragments_and_send_no_cards()` | Checks zero template rendering and compact unchanged responses. |
| `test_only_changed_device_fragment_is_returned_and_restart_resets()` | Checks per-card/per-tab deltas and process reset behavior. |
| `test_broker_loss_and_mqtt_expiry_cannot_leave_green_online()` | Checks connection/TTL changes use current MQTT state. |
| `test_job_sources_invalidate_and_timeouts_progress_without_new_mqtt()` | Checks persisted/remote changes and time-dependent expiry. |
| `test_state_cache_reuses_decoded_data_and_notices_replace_delete_corruption()` | Checks no redundant parsing and runtime-file invalidation. |
| `test_login_and_action_results_remain_private_and_json_requires_auth()` | Checks two-session isolation, retained private flashes and blocked expired commands. |
| `test_shared_html_escapes_device_and_job_payloads()` | Checks unsafe device/job text is escaped inside shared fragments. |
| `test_script_entry_uses_waitress_once_instead_of_development_server()` | Checks direct startup uses Waitress and never Flask.run(). |

`tests/vm/dashboard_browser.cjs` runs an optional real Chromium/Waitress check. Its localhost-only Python fixture uses `fake_action()`, `add_jobs()`, `change_job()` and `restart_cache()` exclusively inside the test process; these endpoints do not exist in the production application. The test covers login, incremental updates, no navigation on commands, confirmation cancellation, XSS escaping, job focus/scroll, private results, network recovery, hidden-tab pause, process-cache reset, mobile width and session expiry. All external device/MQTT work is mocked.


## Shared CLI inspection: `shared_modules/cli.py`

| Function / block | What / why |
|---|---|
| `add_version_argument()` | Reads root `VERSION` once when building a parser and registers argparse’s version action; all Python entry points reuse the same version source. |
| `parse_service_cli()` | Defines service help/version, rejects unsupported arguments, and returns only for a normal no-argument start; called before service config/dependency imports to prevent accidental startup during inspection. |
| Entry-point `if __name__ == "__main__"` inspection blocks | Apply the shared parser to direct service execution only, preserving existing import behavior and one-process Waitress startup. |
| MQTT direct-file path setup | Adds the project root so both direct-file execution and imported callers find the same `shared_modules.cli`; publishing remains in the existing MQTT implementation. |
| Power-script preamble | Sources common definitions, calls `power_script_cli()` with that action’s description, then `load_control_status()`; no-argument paths keep original command arguments and status transitions. |

## `tests/test_cli.py`

| Function | What / why |
|---|---|
| `CliTests` | Groups the checks of help, version, wrong arguments and the four power scripts. |
| `test_service_inspection_precedes_dependencies_and_private_configs()` | Launches all three service CLIs from another directory with Python `-S` (no installed site packages), covering help/version, unknown flags and positional errors before startup. |
| `test_publisher_version_precedes_input_and_publication()` | Blocks private-config opening/publication and verifies version exits without required publishing options. |
| `prepare_scripts()` | Creates a disposable scripts/VERSION install for tests so shell checks cannot use host power commands. |
| `test_power_inspection_and_errors_never_enter_privileged_setup()` | Traps id/sudo/shutdown/Python and installs invalid agent config/library; all four scripts must inspect/reject arguments without invoking setup or writing runtime state. |
| `test_power_actions_preserve_root_sudo_argv_and_failure_status()` | Captures all four real script argv paths using stubs, for root/non-root and success/failure; verifies exact original delay/cancellation arguments and exit status without a real power action. |

`tests/test_dashboard.py` patches `sys.argv` to an actual no-argument `app.py` invocation in its runpy startup test; unittest runner arguments are not service arguments. `config.example.py` includes optional panel `keepalive` (default 60) consumed by the existing shared long-running MQTT client. Both disclaimer blocks remain in README with project-local links.


## Prepared dashboard and lazy job interfaces

| Function / method / block | What / why |
|---|---|
| `PanelDashboardCache.prepare()` | Shares one build under a lock per source generation, expiry deadline or backwards clock step; warm polls avoid state loads/status construction/job evaluation. Returned view is private read-only app state. |
| `PanelDashboardCache._sync()` | Skips all source comparison for the same prepared object, prunes removed devices, rebuilds only changed escaped status sources, and resets job rows only when their source changes. |
| `PanelDashboardCache._job_window()` | Lazily renders missing rows up to a requested count, reuses each row across window sizes, and returns total/count metadata; cache stores at most one HTML string per retained row. |
| `PanelDashboardCache.job_window()` | Returns one device’s expanded prefix under the render lock without retaining per-browser windows. |
| `build()` (nested in `build_remote_device_statuses()`) | Loads runtime/job sources once under their existing locks and MQTT once; constructs stable status/job views, removes display-only remaining seconds, and returns the earliest future freshness/timeout deadline. |
| `payload_and_age()` (nested in `build_device_status()`) | Passes the optional common MQTT snapshot/time to the existing receive-age resolver so batch evaluation stays consistent. |
| `dashboard_response()` | Adds fresh server epoch and display time to a response outside shared HTML, allowing independent browser clocks without shared cache churn. |
| `older_device_jobs()` | Protected GET `/api/jobs/<device_id>?limit=N`; validates device/count and returns an escaped current prefix without mutating history or executing commands. |
| `dashboard_updates()` | Validates optional JSON `jobs` counts alongside existing revision/instance cursors; rejects non-object, unknown-device, boolean, negative and over-limit windows before rendering. |
| `index()` | Uses the configured initial batch; explicit `?jobs=all` preserves a no-JavaScript path to all retained jobs. |
| `apply_job_timeout()` | Keeps existing countdown/terminal classification and additionally exposes a stable numeric `timeout_deadline`; batch callers provide one time and the browser only displays remaining seconds. |
| `get_remote_command_state_received_at()` | Accepts the same optional MQTT snapshot so provisional-versus-remote precedence uses one coherent receive view. |
| `updateClocks()` | Updates only age/countdown text once per visible second using server epoch plus monotonic browser elapsed time; never changes authoritative state or sends requests. |
| `syncClock()` | Resynchronizes the local display clock after each successful shared/older-job response. |
| `updateMoreButton()` | Hides the older-jobs button after all available rows are loaded and disables duplicate pending loads. |
| `requestMoreJobs()` | Queues one bounded next-prefix request per device; normal polling and loads use the same request queue. |
| `applyFragments()` | Applies shared status/job responses, updates loaded-count metadata and button state, and synchronizes display clocks; no session data enters fragments. |
| `atBottom()` / scroll / wheel / keydown callbacks | Detect user demand for older rows; support an initially non-scrollable five-row list, keyboard navigation, and ignore programmatic scroll while replacing rows. |
| Older-jobs click callback | Offers an accessible explicit load/retry action using the same queue as scroll/key demand. |
| Visibility callback | Pauses both polling and the display-clock interval while hidden; resumes clocks/polling once visible. |
| `[hidden]` CSS rule | Makes hidden controls reliably disappear despite the existing generic button display rule. |

`DASHBOARD_JOB_PAGE_SIZE` has minimum 1 and is capped by the retention limit; `MQTT_CONFIG.log_payloads` is optional (default False). The existing monitor, MQTT transport, action allow-lists, direct-agent behavior, persistence formats and command CLI flags are preserved. Snapshot keys include MQTT revision/connectivity, ping measurements, provisional actions, WoL activity, device settings and runtime/job file identities. Server deadlines cover integer-second MQTT TTL expiry, stale monitor measurements and every active retained job, including unloaded rows.

## Performance regression functions in `tests/test_dashboard.py`

| Function | What / why |
|---|---|
| `seed_jobs()` | Writes a full bounded example source in one fixture save. |
| `test_prepared_snapshot_reuses_all_work_and_batches_source_loads()` | Requires exactly two state loads on a cold build and zero loads/status builds/timeout evaluations/renders across unchanged polls from two clients. |
| `test_age_and_countdown_do_not_invalidate_before_server_deadline()` | Requires clock-only polls to reuse HTML, then verifies server timeout at the exact deadline. |
| `test_prepared_cache_enforces_mqtt_and_monitor_expiry_and_clock_rewind()` | Tests integer TTL boundary, monitor expiry and backwards server clock invalidation without new MQTT messages. |
| `test_prepared_sources_invalidate_on_runtime_jobs_mqtt_actions_and_wol()` | Exercises source changes including expected state, MQTT hostname, provisional action, WoL activity and device configuration. |
| `test_external_source_replacement_corruption_and_deletion_invalidate_prepared_view()` | Ensures file replacement, corruption and deletion cannot retain stale prepared data. |
| `test_lazy_jobs_render_only_requested_rows_and_reuse_bounded_row_cache()` | Verifies initial five of 100, five extra renders for a ten-row window, row reuse, independent browser windows, full retained data and no-JavaScript access. |
| `test_expanded_windows_stay_current_on_new_jobs_and_timeout()` | Verifies inserted jobs reorder expanded prefixes correctly and server timeout remains active on older-job requests. |
| `test_job_window_auth_validation_escape_and_no_shared_session_data()` | Tests protected/escaped read-only windows, private headers and invalid input bounds. |
| `test_mqtt_payload_logging_is_optional_without_silencing_errors()` | Checks absent/False/True logging settings, receive state updates and retained-control/disconnection messages. |
| `test_prepared_cache_build_is_serialized_across_threads()` | Starts six simultaneous readers and requires exactly one shared preparation build. |
| `read()` (nested in that test) | Synchronizes concurrent fixture callers at a barrier before reading the cache. |

The browser fixture also defines `add_clocks()` (receive time plus a short active deadline) and `many_jobs()` (a 30-row retained source), only inside the test process. Browser checks cover local clock ticks without DOM replacement, server timeout, initial batching, explicit/wheel/keyboard expansion, failed-read retry and serialization with a delayed global poll. Production has no `_test` routes.


- `test_unloaded_job_deadline_still_updates_active_count()` verifies that an active older job outside the initial five still expires server-side, updates the active count, remains available on expansion and leaves persisted data unchanged.
- `test_custom_initial_batch_does_not_change_retention()` verifies a configured two-row initial batch independently of the retained job count.
- `_job_window()` appends a small scroll-for-more sentinel when older rows exist, providing a scroll target even if the initial batch exactly fits the list. It disappears after the complete prefix is loaded.


## Waitress configuration and bounded JSON state reuse

| Function / block | What / why |
|---|---|
| `homelab-panel/modules/panel_config.py::check_settings()` | Runs first in `app.py`. Compares the two active Python configs with the names this version uses and raises one error that lists every missing setting and every name that is not used. Prevents a misspelled or outdated protection from being ignored. Values are never printed. |
| `unknown_keys()` | Walks a group and its subgroups and returns the full name of each key that is not in the matching description (`CONFIG_KEYS`, `REMOTE_DEVICE_KEYS`, `LOCAL_SERVER_KEYS`). |
| `homelab-panel/modules/panel_server.py::server_options()` | Merges the supported Waitress keys with Pi starting defaults, trims the bind string, validates positive integer values/port range, rejects unknown keys, and returns a new dict. Runs before worker startup so a typo cannot silently select different settings. It never imports Waitress, starts threads or accesses devices. |
| `PanelJsonCache._signature()` | Builds the common device/inode/mtime/ctime/size identity from stat or fstat; identifies the actual opened source, including external replacements. |
| `PanelJsonCache._forget()` | Removes one retained entry and subtracts its source size under the cache lock; keeps LRU eviction/error accounting consistent. |
| `app.py` configuration block | Calls `check_settings()`, then resolves WEB_SERVER_CONFIG through server_options and STATE_CACHE_CONFIG through the PanelJsonCache constructor before workers are created. |
| `app.py` direct startup block | Imports Waitress before runtime start, validates existing web auth, starts the MQTT/status runtime once and serves using WEB_SERVER_OPTIONS. The import path preserves existing auth/runtime behavior. |
| `homelab-controll.service` | Starts `app.py` from the placeholder folder `/opt/homelab-panel`; the comment identifies configurable threads. Settings live in config.py, not unit command-line flags. |

The supported options and their units/defaults are exhaustively listed in README and config.example.py. max_bytes bounds the combined on-disk size of retained JSON sources, not Python heap usage. Oversized sources remain readable; jobs/history limits and prepared/HTML cache bounds retain their own meanings. Disabling JSON reuse does not disable the other cache layers. Dynamic web pages and actions keep private/no-store, and power confirmation still uses live probes.

## `tests/test_pi_runtime.py`

Each check loads the real panel with mocked background I/O and temporary files; no real broker/device/power command is contacted.

| Function | What / why |
|---|---|
| `PiRuntimeTests.setUp()` | Load the real panel with mocked background I/O and disposable state files. |
| `source()` | Write a cache source and return its path and exact serialized size. |
| `test_json_cache_evicts_least_recently_used_file_by_count()` | Warm reads update recency; evicted data reloads without altering disk. |
| `test_total_source_budget_and_oversized_bypass_preserve_data()` | The combined byte budget is enforced; large files are readable, uncached. |
| `test_disabled_cache_reopens_sources_and_keeps_no_entries()` | Diagnostic bypass affects JSON reuse only and returns independent reads. |
| `test_cache_releases_accounting_on_corruption_delete_and_growth()` | Failures and oversized replacements cannot leave stale retained objects. |
| `test_concurrent_cold_reads_parse_once_and_return_isolated_objects()` | Waitress readers share a parse without exposing mutable cached state. |
| `test_repeated_runtime_update_skips_write_but_real_changes_persist()` | Repeated boot IDs do not write the SD card or invalidate the dashboard. |
| `test_noop_does_not_hide_new_missing_or_invalid_runtime_records()` | Absent keys, invalid records and new devices still receive durable writes. |
| `test_cache_configuration_rejects_invalid_limits()` | Fail before startup for mistyped booleans, nonintegers or invalid budgets. |
| `test_server_options_validate_and_do_not_mutate_user_config()` | All supported values pass through; unknown/invalid settings fail closed. |
| `test_direct_start_applies_config_and_imports_server_before_workers()` | The normal app entry uses actual config values and starts each runtime once. |
| `read()` | Synchronize cold readers so they contend for the production lock. |

The test-only macOS path normalization in test_home_assistant.py uses Path.resolve() before asserting exact action argv, matching the existing production realpath guard. It does not relax containment or executable checks.

The browser fixture creates its real Waitress server from WEB_SERVER_OPTIONS, overriding only the localhost bind and ephemeral port. Its clock check brings the page forward and waits for observed age/countdown movement with a seven-second bound instead of assuming a tick within a fixed sleep. add_clocks() uses a ten-second test-only deadline; production JavaScript and power/job timing are unchanged.


## Executable build and runtime paths

| Function / command | What / why |
|---|---|
| `shared_modules/runtime.py::project_root(source_file)` | Retains source-relative installation lookup; frozen services use the launcher's absolute `HOMELAB_ROOT`, keeping configs/state/scripts out of temporary extraction storage. |
| `resource_root(source_file)` | Finds frozen read-only assets under `_MEIPASS` or the source root. The panel explicitly locates its Flask templates/static directory here. |
| `shared_modules/packaged.py::main(role)` | Parses help/version/root before config I/O; dispatches server, client listener/status, MQTT and shell helpers to existing implementations. Validates external config presence, exports the root/helper executable, restores the system library path for external commands and runs the service once. |
| `packaging/server.py`, `packaging/client.py` | Small executable entry blocks selecting the role and returning dispatcher status. |
| `packaging/build.py::main()` | Requires a Linux venv; stages a public-input allow-list in temporary storage, invokes the spec, verifies both versions, copies final executables, writes hashes/platform metadata and cleans intermediates. `--output`, `--help`, `--version` expose build controls. |
| `packaging/homelab.spec` | Analyzes each service and shared helpers, excludes active `configs`, embeds VERSION and server web assets, and produces two console one-file executables. |
| `control_helper()` shell function | Routes JSON/history work to the inherited `HOMELAB_HELPER_EXECUTABLE control-helper`, or runs the shared Python file in source installations. `--` preserves positional text beginning with a dash. |
| `mqtt_pub()` shell function | Uses that executable's `mqtt` command when provided, otherwise the Python publisher; keeps payload on stdin, config credentials off argv and failure propagation. |
| `shared_modules/control_helpers.py::json_get()` | Prints one dotted setting from the JSON config for the shell library, from source and from the executable. |
| `append_history()` | Locks the history, classifies the command, appends and caps the events and replaces the file atomically; a broken file starts a new history. |
| `history_payload()` | Prints the history as compact JSON, or an empty list when the file is missing or broken. |
| `control_helpers.cli_main()` | Parses `json-get`, `append-history`, `history-payload` positional arguments plus top-level help/version; performs no service startup. |
| `shared_modules/mqtt.py::publish_message()` | Uses `EXECUTABLE mqtt --request-stdin` in a bundle and the Python file otherwise; retains bounded private-stdin worker protocol. |
| `python3 -m venv .venv`, `pip install -r dependencies.txt` | Create the ignored build environment and install the pinned runtime/build dependencies. |
| `HOMELAB_BINARY_DIR=... python -m unittest discover -s tests/vm -v` | Tests the executables in that folder; no real power commands or external MQTT services. |
| `sha256sum -c SHA256SUMS` | Verify final binaries against their recorded checksums. |

## Packaging regression tests

`tests/test_packaging.py`, class `PackagingTests`:
- `test_source_paths_ignore_frozen_environment()` preserves source-relative behavior.
- `test_frozen_resources_and_writable_root_are_separate()` distinguishes external state from embedded assets.
- `test_frozen_publish_dispatch_and_secret_stdin()` checks executable re-entry, timeout and private worker input.
- `test_moved_helpers_preserve_history_and_json()` checks the shell helpers: Unicode, bounded history, categories and corrupt-file recovery.

`tests/vm/test_executables.py`, class `ExecutableTests` (requires `HOMELAB_BINARY_DIR`):
- `setUp()` creates a temporary source-free installation and resolves built binaries.
- `run_binary()` executes a bounded CLI check outside the checkout.
- `test_inspection_missing_config_and_helper_dispatch()` checks CLI and actionable missing-config errors without startup.
- `test_outdated_settings_stop_the_server()` checks the clear error in the real executable.
- `test_real_bounded_mqtt_transport()` adapts the existing localhost wire checks through each real binary; nested `publish()` invokes the external config/stdin CLI.
- `broker()` / nested `serve()` provide a loopback-only acknowledging MQTT peer. It sends only the messages that a test gives it, packed by `publish_packet()`.
- `test_client_refuses_a_retained_command()` sends a retained and a live command to the real listener; only the live one runs, and the warning is in the log and history.
- `service()` always terminates test services and checks for startup tracebacks.
- `test_server_templates_static_auth_and_external_state()` starts frozen Waitress using external config and bundled assets, checks HTTP auth/static/template responses.
- `test_client_services_and_frozen_shell_bridge()` starts both agent modes, checks MQTT traffic, and invokes shell history helpers with system Python trapped.

## Shared test set-up

`tests/support.py`. Every test file imports it first.

| Function / class | What / why |
|---|---|
| `GuardError`, `guard()` | An audit hook that stops writes outside `tests/.work/`, programs other than Bash and Python, and network use. With the real packages, connections to `127.0.0.1` are allowed. |
| `remove_temporary_files()` | Deletes this run's files in `tests/.work/` when Python ends. |
| `get_when_ready()` | Asks a server that may still be starting for a page, with a clean connection for every attempt. |
| `example_configs()` | Builds the modules `configs.config` and `configs.devices` from the example files. |
| `load_agent()` | Loads one agent program from a temporary installation with example or given settings. |
| `load_panel()` | Loads the real `app.py` with example or given settings, without threads and without a broker. |

`tests/simulated.py` stands in for the packages. `HOMELAB_REAL_LIBRARIES=yes` uses the real ones.

| Function / class | What / why |
|---|---|
| `install()`, nested `module()` | Registers the stand-ins under the real package names. |
| `Undefined` (`__bool__()`, `__str__()`), `Markup`, `to_json()`, `look_up()` with nested `item()` and `attribute()`, `Names.__missing__()` | Jinja's rules for missing values, safe HTML, the `tojson` filter and `a.b` against `a['b']`. |
| `JinjaToPython` (`call()`, `visit_Attribute()`, `visit_Subscript()`, `visit_BinOp()`), `compile_expression()` | Translate a Jinja expression to Python, where `value|filter` has another meaning. |
| `Template` (`parse()`, `run()`, `output()`, `tag_if()`, `tag_for()`, `tag_set()`, `tag_with()`, nested `render()`) | Renders the project's real templates with HTML escaping. An unknown tag or filter is an error. |
| `Response` (`location()`, `get_data()`, `get_json()`), `Values.get()`, `Current.__getattr__()`, `Session` (`__getitem__()`, `__setitem__()`, `__delitem__()`, `__iter__()`, `__len__()`) | Flask's answer, query/form values, request and session. |
| `Flask` (`route()`, nested `register()`, `get()`, `post()`, `before_request()`, `after_request()`, `run()`, `test_client()`, `handle()`) | Routes and hooks; `handle()` runs one request. |
| `Client` (`open()`, `get()`, `post()`, `session_transaction()`) | One browser with its own session. |
| `url_for()`, `redirect()`, `jsonify()`, `flash()`, `get_flashed_messages()`, `render_template()` | The Flask functions that the panel uses. |
| `must_be_replaced()`, `CallbackAPIVersion` | Waitress and Paho entry points; using them without a test double is an error. |

`tests/test_guard.py`

| Function / class | What / why |
|---|---|
| `GuardTests`: `test_writes_outside_are_stopped()`, `test_programs_and_network_are_stopped()`, `test_work_folder_is_allowed()` | Prove that the guard works, also through links and folder handles. |
| `HelperTests.test_waiting_for_a_server_survives_refused_connections()` | The executable tests wait correctly for a server that starts slowly. |
| `SimulatedTests.test_templates_behave_like_jinja()` | Compares the template stand-in with documented Jinja results. |

## `tests/test_current_version.py`

| Function / class | What / why |
|---|---|
| `SettingsTests`, `refused()` | Start the panel with wrong settings and check that nothing ran and every problem is named. |
| `test_every_setting_is_required()` | A missing setting is an error, not a silent default. |
| `test_a_removed_protection_cannot_look_active()` | An outdated protection setting stops the start, and its value is not printed. |
| `test_unknown_keys_are_named_at_every_level()` | Unknown keys in groups, devices and buttons are named. |
| `AllowedSettingsTests`: `test_optional_keys_helpers_and_empty_groups_are_accepted()`, `test_the_known_names_are_those_in_the_examples()` | Correct settings start, and the check always matches the example files. |
| `HistoryTests`: `test_stored_and_shown_events_have_only_current_fields()`, `test_broken_remote_history_still_shows_local_events()`, `test_merged_jobs_keep_only_what_the_agent_sent()` | Stored events, the history page and the merged job list. |
| `AgentTests`: `test_a_command_without_a_script_is_reported_at_start()`, `test_a_new_boot_is_recorded_once_with_current_fields()` | The listener explains commands it cannot run; the status indicator records a new boot once. |
| `ServiceTests.test_service_paths_exist_in_the_project()` | The example systemd units start files that exist. |
| `ReleaseTests`: `test_version_is_the_same_everywhere()`, `test_executables_were_built_for_this_version()`, `test_code_map_names_every_function()` | Version numbers, executables, checksums and this file are up to date. |

## `tests/test_retained_commands.py`

| Function / class | What / why |
|---|---|
| `command()`, `AgentTests` (`setUp()`, `receive()`, `history()`) | Deliver messages to the real listener without threads or a broker. |
| `test_no_retained_command_runs()`, `test_live_commands_still_run()` | Every configured command is refused when retained and runs when live. |
| `test_the_warning_is_stored_once_and_published_for_the_panel()`, `test_an_earlier_live_delivery_shows_how_old_the_message_is()` | The history gets one warning for each message, with the time when it is known. |
| `test_broken_and_hostile_messages_only_give_a_clean_warning()`, `test_a_full_disk_does_not_stop_the_listener()` | No content or storage error can stop the listener or write false log lines. |
| `PanelTests`: `test_commands_are_sent_without_retain_and_with_the_time()`, `test_the_old_retain_setting_gives_a_clear_error()`, `test_a_retained_panel_command_is_explained()`, `test_the_history_page_shows_the_warning()` | The panel never retains a command and shows the agent's warning. |
| `PublisherTests`, `publish()`: `test_retained_commands_are_refused()`, `test_live_commands_status_and_clearing_still_work()` | The command-line publisher refuses only retained commands. |

## Virtual machine tests: `tests/vm/`

See `tests/vm/README.md` for use. `tests/vm/vm.sh` runs on the host:

| Function | What / why |
|---|---|
| `usage()`, `fail()`, `need()` | Help, error exit, and a check for required programs. |
| `make_state()`, `lock_state()` | Create `.work/vm/` and lock it while it is in use. |
| `list_vms()`, `is_ours()`, `remove_vm()`, `new_run()`, `end_run()` | Find, own, delete, create and end virtual machines; only those of the same chat. |
| `fetch_image()`, `fetch_packages()`, `fetch_downloads()` | Download the Ubuntu image, Ubuntu packages and other files once, and verify signatures or checksums. |
| `boot()` | Starts the isolated virtual machine without a network card, waits for it and reads the result. |
| `save_executables()` | Takes only the four expected files out of the virtual machine's archive. |
| `prepare_kept()`, `run_vm()`, `delete_kept()`, `clean()` | Prepare a reusable machine, run the tests, delete this chat's machines, delete `.work/vm/`. |

`tests/vm/guest.sh` runs inside the virtual machine:

| Function | What / why |
|---|---|
| `refuse()` | Stops outside the test machine. |
| `environment()`, `prepare()` | Install the packages and create one Python environment with the newest and one with the oldest supported packages. |
| `run()`, `as_user()` | Run one check and remember a failure; run it without root. |
| `build()` | Builds the executables in a folder with a space in its name and hands them to the host. |
| `browser()` | Runs `tests/vm/dashboard_browser.cjs` with Chromium. |

`tests/test_vm_script.py` tests `vm.sh` with stand-ins for QEMU and the download programs:

| Function / class | What / why |
|---|---|
| `tearDownModule()`, `wait_until()` | Remove the work folder; wait for a condition. |
| `VmScriptTests`: `setUp()`, `start()`, `vm()`, `start_waiting()`, `started()`, `machines()` | Run `vm.sh` in a small copy of the project and look at what it started and left. |
| `test_run_without_reuse_is_always_new_and_leaves_nothing()`, `test_a_chat_reuses_its_own_prepared_machine()`, `test_a_machine_prepared_differently_is_replaced()` | New and reused machines; exported files. |
| `test_chats_never_use_or_delete_each_others_machines()`, `test_reuse_needs_a_known_chat()`, `test_clean_refuses_a_folder_without_an_owner()` | Machines of other chats are left alone. |
| `test_clean_refuses_while_a_machine_is_running()`, `test_stopping_the_script_stops_only_its_own_machine_at_once()`, `test_after_a_forced_kill_only_the_same_chat_can_delete_the_rest()` | Running machines, stop signals and a forced kill. |
| `test_failures_are_reported_and_a_failed_preparation_is_not_kept()` | Failures are visible. |
