# =============================================================================
# MoOS Justfile — local development recipes (native MoOS or supported build host)
# =============================================================================
# IMAGE builds are the ONLY thing supported locally/WSL2.
# ISO/disk-image recipes are deliberately ABSENT: ISO builds are CI-only
# (.github/workflows/build-iso.yml) because the osbuild/ISO tooling does not
# work on the WSL2 kernel. Offline fallback: a real Fedora VM in Hyper-V.
# CI owns ISO and disk-image production; these recipes are the local OCI loop.
# =============================================================================

image_name := "moos"

# The physical development station also runs the desktop/editor. Keep every
# local image stage in the reviewed envelope; callers can choose explicit
# limits with `just build_memory=6g build_cpu_quota=200000 build_jobs=1 build`.
# memory-swap equals memory, so build containers cannot consume host swap.
build_memory := "8g"
build_cpu_quota := "400000"
build_jobs := "1"

# List available recipes
default:
    @just --list

# Regenerate the optional native Bloom finish from pinned, curated source art.
bloom-art:
    python3 artwork/generate_moos_bloom.py

# Build official OFL-derived family with fonts/meyar-family/requirements.txt.
# Its rejected original-construction controls remain under fonts/meyar/.
meyar-build:
    python3 fonts/meyar-family/build.py sans --otf --output test-results/meyar-family/sans
    python3 fonts/meyar-family/build.py arabic --otf --output test-results/meyar-family/arabic
    python3 fonts/meyar-family/build_arabic_ui.py --fill 'test-results/meyar-family/arabic/MeyarArabic[wght].ttf' --output test-results/meyar-family/arabic-ui --verify
    python3 fonts/meyar-family/build.py mono --otf --output test-results/meyar-family/mono
    python3 fonts/meyar-family/build.py mono-arabic --otf --output test-results/meyar-family/mono-arabic

meyar-check:
    python3 build_files/verify_meyar.py system_files/usr/share/fonts/meyar

# The repo gates — the ones that read what is ABOUT to be shipped.
#
# These existed and nothing ran them. build.sh runs verify_image_experience.py inside the
# container, but the three tests under tests/ were honour-system: not in `just build`, not in
# the CI workflow. Every gate a session added ("a gate now guards this") could go red for
# weeks and no build would notice — which is the same failure AGENTS.md documents for the
# identity gate that ran before `set -e`. A gate that cannot fail a build is a comment.
#
# They run in seconds and need no container, so they go FIRST: a typo in a Konsole group name
# or a Mo AI button pointing at a command that does not exist should cost you 3 seconds, not a
# 20-minute image build.
# Every .NET project in moremote/, built and run the way the image builds do. Needs the dotnet
# SDK. Not part of `check` because that must stay seconds-fast and SDK-free; run it before
# pushing anything under moremote/.
dotnet-check:
    bash moremote/dotnet-check.sh

# Participation needs its hash-pinned API dependencies. Native Qt flow acceptance
# is explicit rather than silently skipped on an SDK-free CI worker.
community-check:
    bash community/check.sh

community-native-check:
    bash community/check.sh --native

# Read-only host inventory, including from VS Code Flatpak. Does not install SDKs.
workstation-check:
    bash scripts/setup-development-machine.sh --check

check:
    bash -n build_files/build.sh
    # bash -n accepts a comment inside a backslash continuation, which
    # silently truncates the command. That shipped and broke every x86 build.
    python3 tests/test_shell_line_continuations.py
    python3 tests/test_usr_local_layout.py
    python3 tests/test_image_state.py
    python3 tests/test_plasma_logout_packages.py
    python3 tests/verify_user_experience.py
    python3 tests/test_device_plan.py
    python3 tests/test_rotation_readiness.py
    python3 tests/test_rotation_backport.py
    python3 tests/test_sensor_matrix_hwdb.py
    python3 tests/test_sensor_module_signature.py
    python3 tests/test_sensor_module_package.py
    python3 tests/test_build_cache_locking.py
    python3 tests/test_analysis_tools_profile.py
    python3 tests/test_fingerprint_login.py
    python3 tests/test_greeter_autofingerprint.py
    python3 tests/test_greeter_rpms.py
    python3 tests/test_moai_do.py
    python3 tests/test_moos_control.py
    python3 tests/test_wallet_preference.py
    python3 tests/test_wallet_image_gate.py
    python3 tests/test_wallet_settings_qml.py
    # The audit journals are the owner's: every suite that names an auditing tool is RUN with
    # the real logger replaced by a trap, and one write fails the gate.
    python3 tests/test_tests_stay_out_of_the_journal.py
    # Every MoOS notification carries the desktop entry of the surface it belongs to.
    python3 tests/test_notification_identity.py
    # SPEC D3: ONE list of settings pages; moos-open's literal arms equal it both ways, every
    # reader offers exactly it, and a broken list offers nothing.
    python3 tests/test_settings_destinations.py
    python3 tests/test_moos_health.py
    # On moos-arm, RDP is MoOS's own remote desktop: never "foreign sharing" to switch off.
    python3 tests/test_remote_edition_guard.py
    # The x86 KIOSK block runs: the input-method and KRDP pages stay hidden, ARM keeps KRDP.
    python3 tests/test_settings_kiosk.py
    python3 tests/test_moai_krunner.py
    python3 tests/test_foreign_app_menus.py
    python3 tests/test_remote_cuda_scaler.py
    python3 tests/test_app_qml_identity.py
    # Text MoOS itself displays may not name another OS or desktop.
    python3 tests/test_user_visible_identity.py
    python3 tests/test_moos_auto_update.py
    # The trust badge is the only place the desktop tells the owner whether
    # the running system is the one MoOS signed. It must read the booted
    # deployment's origin, never assert it.
    python3 tests/test_updater_trust_badge.py
    python3 tests/test_cloud_console_order.py
    python3 tests/test_theme_wallpaper_readback.py
    python3 tests/test_theme_wallpaper_steady_state.py
    python3 tests/test_theme_wallpaper_owner_choice.py
    python3 tests/test_mokernel.py
    python3 tests/test_moai_waydroid.py
    python3 tests/test_android_session_service.py
    python3 tests/test_managed_app_launch.py
    python3 tests/test_moai_app_launch.py
    python3 tests/test_moai_control.py
    python3 tests/test_moai_config.py
    python3 tests/test_moai_settings_module.py
    python3 tests/test_moai_tool_schemas.py
    python3 tests/test_moai_confirmation_flow.py
    # The native tool loop, executed: AgentLoop.js in node, the real window where Qt exists.
    python3 tests/test_moai_agent_loop.py
    # The read-only inspector: closed grammar, redacted output, nothing but reads.
    python3 tests/test_moos_inspect.py
    python3 tests/test_moai_skills.py
    # Every tool and playbook MoOS declares has a name in both languages in Mira's window.
    python3 tests/test_mira_names_every_capability.py
    python3 tests/test_mira_capture_policy.py
    python3 tests/test_moai_rail_layout.py
    # Mo AI's brain is a cloud API and nothing is ever downloaded to the
    # machine. Free, no-card providers must exist and come first.
    python3 tests/test_moai_cloud_only.py
    # No externally reachable moai-do action may START a local engine.
    # install-openclaw still called setup_brain_impl after do_setup_brain
    # was guarded — and Mo AI can name install-openclaw.
    python3 tests/test_moai_no_local_start_path.py
    python3 tests/test_moos_fast_remote.py
    python3 tests/test_moai_workspace.py
    python3 tests/test_moai_hybrid.py
    python3 tests/test_moos_open_qdbus.py
    # The image gate's own router parser, run on this tree before the merge:
    # the x86 image build that normally runs it does not run on pull requests.
    python3 tests/test_image_gate_source_parser.py
    python3 tests/test_moai_http_security.py
    python3 tests/test_moai_gateway_streaming.py
    python3 tests/test_moai_gateway_response_lifetime.py
    python3 tests/test_mira_free_gateway.py
    python3 tests/test_moai_credential_store.py
    python3 tests/test_moos_cloud_audio.py
    python3 tests/test_fwupd_refresh_policy.py
    python3 tests/test_flatpak_user_update.py
    python3 tests/test_flatpak_fonts.py
    python3 tests/test_app_update_units.py
    python3 tests/test_boot_path_authorities.py
    python3 tests/test_memory_policy.py
    python3 tests/test_canary_base_state.py
    python3 tests/test_compose_root_home.py
    python3 tests/test_compose_dbus_state.py
    python3 tests/test_compose_runtime_transaction.py
    python3 tests/test_arm_pristine_base.py
    python3 tests/test_plasma_canary_compose.py
    python3 tests/test_plasma_canary_version.py
    python3 tests/test_plasma_login_state.py
    python3 tests/test_visual_frame_gate.py
    python3 tests/test_oracle_deploy.py
    python3 tests/test_exec_bits.py
    # CI never runs `npm run build`; the image ships the COMMITTED controller bundle, and
    # moremote/.gitignore hides the very directory it lives in. This catches an index.html
    # pointing at an asset that never made it into git — which serves a blank page with a 200.
    python3 tests/test_shipped_bundle_is_tracked.py
    python3 tests/test_release_workflow_safety.py
    python3 tests/test_public_iso_delivery.py
    python3 tests/test_ci_proof_channel.py
    python3 tests/test_release_candidate_script.py
    python3 tests/test_pr_image_gates_workflow.py
    python3 tests/test_seal_arm_deployment.py
    # The aarch64 edition has its own CI workflow (build-arm.yml) with its own gate
    # list, and these two lived ONLY there. `just check` was therefore green while
    # the ARM build failed -- which is exactly how a bootc-updater regression got
    # pushed on 2026-09-07. test_gate_coverage.py now keeps the two lists in sync.
    python3 tests/test_moos_arm.py
    # The overlay is shared byte-for-byte; the `systemctl enable` lines are not. Three MoOS
    # units shipped disabled on the maintainer's A1 because only build.sh ever enabled them.
    python3 tests/test_arm_unit_enablement.py
    python3 tests/test_arm_initramfs_size.py
    python3 tests/test_arm_dracut_home.py
    # These four also lived only in workflow YAML: the first two in both build
    # workflows, the others in the disk and ISO release workflows. All four pass
    # locally and always did -- nothing was broken, they were simply unrunnable
    # from the one command contributors are told to use.
    python3 tests/test_moai_free_policy.py
    # P3.3 and P5.4: the case set and the budgets are contracts even where the
    # measurement itself needs a booted machine and a cloud brain. What CI holds is
    # that every expected tool exists, every tier has every budget with the
    # measurement that justifies it, and a probe that cannot run is never a zero.
    python3 tests/test_moai_action_selection.py
    python3 tests/test_moos_speed_budgets.py
    # P4.1: one authority for every app transaction. The rule was written in moai-do's
    # own comment and then broken twice, in the two places a person meets first.
    python3 tests/test_one_app_transaction_authority.py
    # Two gates that existed and were never executed by anything — by `just check`, by a
    # workflow, by anyone. A test nothing runs is not a gate; it is a file that passes in
    # one second and proves nothing. Both pass today, which is exactly why nobody noticed.
    python3 tests/test_post_update_deployment.py
    python3 tests/test_moplayer_mpris_registration.py
    python3 tests/test_arm_appstream_refresh.py
    python3 tests/test_moai_runtime.py
    python3 tests/test_remote_portal_layout_refresh.py
    # And the gate that stops this recurring: a test file nothing runs is not a gate.
    python3 tests/test_every_gate_is_run.py
    # What Git refuses to track, the builder should refuse to read. Two rules named
    # paths that never existed while 196 MB entered the build context beside them.
    python3 tests/test_build_context_excludes_local_scratch.py
    # P6.3: how a base security update actually reaches a machine. The nightly cannot
    # ship one and never could; the release cycle is the only path, so the claim and
    # the mechanism are held together here.
    python3 tests/test_security_update_reachability.py
    # P2.5: without a blur pass behind it, 0.22 alpha is a window, not glass. Proved
    # on a real Qt engine against a real kwinrc, both ways.
    python3 tests/test_moos_clarity_without_blur.py
    python3 tests/test_windows_installer_folder.py
    python3 tests/test_material_state.py
    python3 tests/test_material_state_qml.py
    python3 tests/test_design_studio_reference.py
    python3 tests/test_moai_hermes.py
    python3 tests/test_release_partition_roles.py
    python3 tests/test_iso_install_gate.py
    python3 tests/test_installer_mount_cleanup.py
    python3 tests/test_installer_private_state.py
    python3 tests/test_installer_mount_namespace.py
    # Every gate any workflow runs must also be runnable from `just check`.
    # A root unit executing a script from $HOME is a privilege boundary nobody
    # sees until they look. One was live on the A1 for eight days.
    python3 tests/test_no_privileged_user_writable_units.py
    python3 tests/test_index_policy_consumer.py
    # A program killed while reading Baloo's LMDB index pins a snapshot; the release
    # timer frees it (a real dead reader grows a private index until it does).
    python3 tests/test_index_readers.py
    # Every failure dump in the x86 boot proofs was written `2>/dev/null >&2`,
    # which points stdout at the /dev/null fd 2 was just set to. All 14 printed
    # a heading and nothing else, so the ISO gate that blocks the x86 release
    # train has been failing blind since 2026-08-23.
    python3 tests/test_diagnostic_redirection.py
    # Assets were checked for $HOME shadowing; CODE was not. Mo AI and Mo Remote
    # ran from ~/.local/lib on the A1 for two days while this section reported
    # "no user-level copy is shadowing a MoOS asset".
    python3 tests/test_selfcheck_unit_shadowing.py
    python3 tests/test_failed_unit_queries.py
    python3 tests/test_session_display_diagnostics.py
    python3 tests/test_selfcheck_document_portal.py
    # Mo PC Remote IS the screen on cloud and ARM. A crash past StartLimitBurst
    # left it dead until reboot on every edition; the recovery unit existed only
    # in one machine's $HOME. It must recover a crash without overriding the
    # owner's `systemctl --user stop`.
    python3 tests/test_mo_remote_watchdog.py
    python3 tests/test_crash_probe_hygiene.py
    python3 tests/test_frequent_timer_journal.py
    # Each build script has its own `systemctl --global enable` list, so a unit
    # added to one and not the other is invisible drift: nothing fails and the
    # feature just does not exist on the other editions.
    python3 tests/test_edition_unit_parity.py
    # `xdg-mime query default` returns a NAME. Which FILE wins is XDG precedence,
    # and a stale $HOME entry pointing at a deleted program kept the name right
    # while every moos:// link on the A1 was dead.
    python3 tests/test_selfcheck_url_handler.py
    python3 tests/test_gate_coverage.py
    python3 tests/test_firewall_migration.py
    python3 tests/test_hardware_adapt_lifecycle.py
    python3 tests/test_hardware_adapt_zram_availability.py
    python3 tests/test_hardware_display_probe.py
    # Execute the real signed-origin parser against rpm-ostree-shaped fixtures;
    # string checks cannot detect a JSON path that is absent on deployed MoOS.
    python3 tests/test_moos_verify_origin.py
    python3 tests/test_ostree_origin.py
    # Troubleshooting reports must not commit an owner's phone number or an
    # allow-all phone-channel policy as though it were a safe product default.
    python3 tests/test_docs_privacy.py
    # Git history owns old plans and session screenshots. Keep one current state
    # file, one product plan, and no broken links to retired material.
    python3 tests/test_repository_hygiene.py
    # The kernel half of "the remote feels slow": BBR must be both asked for and loadable, and
    # every key must exist on the kernel that will read it. Both failures are silent otherwise.
    python3 tests/test_kernel_network_tuning.py
    # Claim and recovery for a headless cloud account's PIN — both failures look like a healthy server.
    python3 tests/test_cloud_set_pin.py
    # A headless account chooses its desktop's size; choosing never restarts its only screen.
    python3 tests/test_cloud_display_size.py
    # The measurement rig is a second compositor: its socket, home and bus must never be the owner's.
    python3 tests/test_compositor_rig.py
    python3 tests/test_cloud_subid_range.py
    python3 tests/test_moai_ports_fail_closed.py
    python3 tests/test_moai_service_lifecycle.py
    python3 tests/test_openclaw_bootstrap_noop.py
    # A connect burst must coalesce into ONE pipeline build, and idle teardown must stay immediate.
    python3 tests/test_remote_rebuild_debounce.py
    # Every rebuilt pipeline must give its PipeWire remote back: 67 orphaned clients on the A1.
    python3 tests/test_remote_pipewire_fd.py
    python3 tests/test_remote_screen_target.py
    python3 tests/test_greeter_crash_recovery.py
    python3 tests/test_task_manager_integration.py
    python3 tests/test_qml_host_platform.py
    # The frame rate a viewer asks for is the one sent: videorate max-rate does not limit a ScreenCast.
    python3 tests/test_remote_frame_pacer.py
    python3 tests/test_remote_connection_lifecycle.py
    python3 tests/test_remote_start_lifecycle.py
    python3 tests/test_remote_prelogin_management.py
    python3 tests/test_remote_async_lifecycle.py
    python3 tests/test_remote_logout_revocation.py
    python3 tests/test_remote_dotnet_dependencies.py
    python3 tests/test_remote_data_dir.py
    python3 tests/test_remote_power_policy.py
    python3 tests/test_remote_transfer_security.py
    python3 tests/test_remote_clipboard_runtime.py
    python3 tests/test_wayland_display_resolver.py
    python3 tests/test_boot_branding_tool.py
    # Plymouth's 4K hero assets must downsample, and its logo/field must stop
    # resampling after the bounded entrance.
    python3 tests/test_boot_splash_polish.py
    python3 tests/test_plymouth_packages.py
    python3 tests/test_arm_recovery_plymouth.py
    python3 tests/test_arm_recovery_boot.py
    python3 tests/test_arm_recovery_startup.py
    python3 tests/test_plymouth_srpm_extraction.py
    python3 tests/test_language_pack_transaction.py
    # Phone alerts are explicit, generic and event-driven: never mirror desktop content or poll idle.
    python3 tests/test_remote_background_alerts.py
    # Input must not block the socket that carries the pings the quality ladder measures.
    python3 tests/test_input_off_socket_thread.py
    # Raising the resolution ceiling must not change what an old cached client's `scale` means.
    python3 tests/test_remote_resolution_ceiling.py
    python3 tests/test_remote_h264_fallback.py
    python3 tests/test_remote_video_health.py
    python3 tests/test_remote_frame_transport.py
    python3 tests/test_remote_source_geometry.py
    python3 tests/test_remote_display_geometry.py
    python3 tests/test_remote_weak_link.py
    python3 tests/test_remote_h264_single_slice.py
    # The SECOND reason iOS refused the stream: no format caps meant the encoder took
    # pipewiresrc's BGRx as 4:4:4 and shipped High 4:4:4 Predictive (profile_idc 244),
    # which no phone can hardware-decode. Desktop Chrome decodes it in software and
    # reports everything healthy, so only a gate catches this.
    python3 tests/test_remote_h264_chroma.py
    python3 tests/test_remote_toolbar_edge.py
    python3 tests/test_remote_input_mode.py
    # One scroll convention across the controller, the portal and BOTH agents. The two
    # injectors disagreed about which way is down and the repair landed in the shared
    # middle, which inverted the wheel on MoOS itself for a release.
    python3 tests/test_remote_scroll_direction.py
    # Seven .csproj files, seven hand-written lists of the SHARED agent sources. A new
    # shared file wired into some of them compiles clean and dies in the image build;
    # `just dotnet-check` says so in under a minute, and this keeps it complete.
    python3 tests/test_dotnet_project_coverage.py
    python3 tests/test_dotnet_sdk_resolver.py
    python3 tests/test_nuget_audit_policy.py
    python3 tests/test_moos_lang_lock.py
    python3 tests/test_arm_release_manifest.py
    python3 tests/test_utm_manifest_resolution.py
    python3 tests/test_utm_install_write_order.py
    python3 tests/test_utm_installer_menu.py
    python3 tests/test_cosign_arm_install.py
    python3 tests/test_remote_live_keymap.py
    python3 tests/test_remote_group_resolution.py
    python3 tests/test_remote_keycode_flush.py
    python3 tests/test_remote_portal_keysyms_sync.py
    # Desktop sound must be enabled everywhere AND bind loopback (the service has no auth).
    python3 tests/test_desktop_sound_reachable.py
    # The visible system sound identity is a complete original MoOS family,
    # not four files that fall back to another theme for most events.
    python3 tests/test_moos_sound_theme.py
    python3 tests/test_remote_audio_is_authenticated.py
    # Linux exposes Remote through the authenticated Tailscale HTTPS proxy only; no raw Wi-Fi or
    # public-interface listener may survive beside it.
    python3 tests/test_remote_linux_network_boundary.py
    python3 tests/test_remote_trusted_devices.py
    python3 tests/test_moos_store_index.py
    # Which AppStream the Store indexes: the user's own Flathub remote, and one revision per URL.
    python3 tests/test_mo_store_index_sources.py
    # Runtimes, add-ons, console tools and BaseApps are not apps; several branches offer stable.
    python3 tests/test_mo_store_index_not_apps.py
    # One bad catalogue entry is skipped with a reason; the index never fails for it.
    python3 tests/test_mo_store_index_catalogue.py
    # Folded search keys, English names, Store categories, branding and content rating.
    python3 tests/test_mo_store_index_search.py
    # What is installed for every kind, App Drop installs outside the catalogue, retired Flatpaks.
    python3 tests/test_mo_store_index_lifecycle.py
    python3 tests/test_mo_store_index_android_policy.py
    # machine.json: hardware facts from files only, unknown is null, free space never on `/`.
    python3 tests/test_mo_store_index_machine.py
    # Compatibility verdicts on fixture machines: blocked/warn reasons, facts, refresh on change.
    python3 tests/test_mo_store_index_compat.py
    # details/<id>.json: the per-app documents, published as one generation by one rename.
    python3 tests/test_mo_store_index_details.py
    # The Store may not offer an app this machine cannot install. The browse
    # index is built from the RUNNING arch's AppStream, but a curated entry with
    # no match was MANUFACTURED into the index -- so eleven x86-only apps, two of
    # them "popular" (Steam, Spotify), were dead buttons on the A1.
    python3 tests/test_store_arch_honesty.py
    # Catalogue v2: the shipped catalogue passes, and every rule the gate added for it
    # (pins, signers, vendor keys, glyphs, copy) is proven to bite on a planted copy.
    python3 tests/test_mo_store_catalog_gate.py
    python3 tests/test_moos_storectl.py
    python3 tests/test_flatpak_transaction_signals.py
    # Mo Store's backend reports progress and the UI owns the words: the
    # job document carries a stable message_key beside its human message,
    # and the UI must branch on the key, never on backend prose.
    python3 tests/test_store_job_language.py
    # Every kind of app through one backend verb set: pinned downloads against a real
    # local TLS server, App Drop and web apps, Android records, updates, permissions,
    # refusals; and a portable Windows program's own prefix, created without a window.
    python3 tests/test_mo_store_backend_kinds.py
    python3 tests/test_mo_store_backend_windows.py
    # A publisher's own signed package through the Store's verbs, and Windows programs copied
    # from one template settings folder.
    python3 tests/test_mo_store_backend2_vendor.py
    python3 tests/test_mo_store_backend2_windows_template.py
    # The index's vendor kind, and what a Windows program's settings folder costs on this disk.
    python3 tests/test_mo_store_backend2_index.py
    # The Windows runtime's own menu builder never writes launchers or file associations.
    python3 tests/test_mo_store_backend2_run_foreign.py
    # Cross-branch Store contracts must run after integration, not remain orphaned.
    python3 tests/test_mo_store_pinned_updates.py
    python3 tests/test_moos_android_apk.py
    python3 tests/test_mo_store_webapp_one_rule.py
    python3 tests/test_store_open_and_ids.py
    python3 tests/test_store_window_words.py
    # One globally importable MoUI module must own identity metrics and shared
    # controls; an app-local copy cannot silently grow back.
    python3 artwork/extract_moos_brand_palette.py --check
    python3 tests/test_moos_design_core.py
    # One page-tab control for first-party windows, driven with real keys and clicks.
    python3 tests/test_tab_strip.py
    # A disabled MoUI.Button is dimmed once; its label stays readable on every scheme.
    python3 tests/test_disabled_control_ink.py
    python3 tests/test_moos_bloom.py
    python3 tests/test_session_continuity.py
    python3 tests/test_login_handoff.py
    python3 tests/test_session_text.py
    python3 tests/test_moos_corner.py
    python3 tests/test_moos_keyboard_touchbar.py
    python3 tests/test_keyboard_policy.py
    python3 tests/test_moos_touchbar_context.py
    python3 tests/test_moos_retired_pins.py
    python3 tests/test_scene_frost.py
    python3 tests/test_session_wallpaper.py
    python3 tests/test_session_auth_material.py
    python3 tests/test_session_appearance.py
    python3 tests/test_login_appearance.py
    python3 tests/test_welcome_viewports.py
    python3 tests/test_moos_motion.py
    python3 tests/test_quiet_lift.py
    python3 tests/test_qtquick_lifetime.py
    python3 tests/test_moos_clock_keyboard.py
    python3 tests/test_panel_center.py
    python3 tests/test_notification_center_presentation.py
    # One answer to "is this session Arabic". Four surfaces read
    # Qt.application.layoutDirection, which follows a translator and not the
    # locale — the Command Center, installer and welcome screen rendered in
    # English on Arabic installs.
    python3 tests/test_moos_one_locale_authority.py
    python3 tests/test_moos_ui2.py
    # Shipped shell QML / theme SVG may not change while THEME_REV stands still.
    python3 tests/test_theme_rev_fingerprint.py
    python3 tests/test_kde_appearance_library.py
    python3 tests/test_kde_wallpaper_adoption.py
    python3 tests/test_shell_text_alignment.py
    # Shipped KConfig keys must sit inside a group, and /etc/xdg must agree
    # with the default Global Theme.
    python3 tests/test_kconfig_group_headers.py
    # A first-party app may not read an undeclared property of its root.
    python3 tests/test_qml_root_references.py
    # Secondary text must reach 4.5:1 on every shipped colour scheme.
    python3 tests/test_secondary_text_contrast.py
    python3 tests/test_theme_role_contrast.py
    python3 tests/test_color_role_migration.py
    # Alt+Tab is a MoOS surface (W7): it takes its reading direction from the LOCALE, because
    # Application.layoutDirection is LeftToRight in every MoOS session including Arabic ones;
    # every duration is guarded by reduced motion; and it still closes a window, really.
    python3 tests/test_moos_switcher.py
    # MoOS Arrange is a KWin script, so a property that does not exist reads as undefined and
    # silently makes its whole && chain false. onCurrentDesktop is exactly that on KWin 6.7.5:
    # the first version arranged nothing and said so. These are the live-measured properties.
    python3 tests/test_moos_arrange.py
    # Nasaq: chosen layouts with memory on KWin tiles, the menu bridge, the group opener, Glide.
    python3 tests/test_moos_nasaq.py
    # The full Launcher must be operable with the keyboard alone: sidebar
    # focus + activation keys, search-field <-> content crossing, Shift+Tab.
    python3 tests/test_moos_launcher_keyboard.py
    python3 tests/test_launcher_adaptive.py
    python3 tests/test_launcher_destinations.py
    python3 tests/test_mova_tablet_mode.py
    python3 tests/test_hub_adaptive.py
    # The bar is ONE capsule: this runs the real merge surgery out of
    # moos-bar-apply against appletsrc fixtures, so a change that can leave
    # a second bottom panel fails here instead of on the owner's desktop.
    python3 tests/test_moos_bar_single_panel.py
    # Motion is sized to the machine: this runs the real hardware probe
    # against fake /sys+/proc+/dev trees, so a classification change that
    # would hand a software renderer a full blur pass fails here.
    python3 tests/test_moos_visual_tier.py
    # Tidal Horizon is one generated silhouette and one portal contract across
    # the wallpaper family, Splash, Login, Lock, Logout and first-party apps.
    python3 tests/test_tidal_horizon.py
    python3 tests/test_tidal_portals.py
    python3 tests/test_moos_theme_safety.py
    python3 tests/test_window_controls.py
    python3 tests/test_theme_shadow_cleanup.py
    python3 tests/test_settings_launcher_shadow.py
    # The bar check never passes without checking; selfcheck/post-update scans see KWin shadows.
    python3 tests/test_moos_shell_hygiene.py
    python3 tests/test_moos_visual_system.py
    # MoOS Command Center is the owned settings front door: every visual command
    # must resolve through a fixed route, and its live status boundary stays
    # read-only, private and atomic.
    python3 tests/test_moos_settings.py
    python3 tests/test_settings_control_center.py
    python3 tests/test_settings_destination_input.py
    python3 tests/test_settings_about_page.py
    python3 tests/test_whats_new.py
    python3 tests/test_desktop_customize.py
    # MoOS restyles six files that belong to plasma-desktop's shell package by
    # dropping its own on top. build.sh and build-arm.sh each assert on the
    # FINISHED image that all six survived and are still ours -- and that list
    # held two of the six. The missing four included the lock screen. This keeps
    # the list derived from the tree, on both architectures.
    python3 tests/test_plasma_shell_overlay.py
    # ...and each of those files is a fork of Plasma at ONE version, while the base tag moves
    # by itself. Plasma 6.8 beta removed a type MoOS's 6.7 lock screen instantiates. The seam
    # registry, its version-keyed sets and the real-greeter probe the image build runs; the
    # runtime half loads the lock screen only where kscreenlocker exists, isolated.
    python3 tests/test_plasma_seams.py
    python3 tests/test_plasma_stable_compose.py
    python3 tests/test_plasma_rederive_inputs.py
    # The weekly Plasma-next canary builds MoOS on KDE's beta packages and can publish nothing.
    python3 tests/test_plasma_next_canary_workflow.py
    # What MoOS can run, and what it calls those things in front of a person.
    # Two halves that can only be checked together: the image installs a Windows
    # runtime so a downloaded .exe just runs, and the runner has to KNOW that --
    # it did not, and offered a large download instead. Also: no engine's brand
    # may ever reach a dialog. A person who downloaded a program wants "Windows
    # programs", not a lesson about which runtime MoOS used.
    python3 tests/test_app_engines.py
    # Every file type MoOS claims must open in something that is actually in the
    # image. mimeapps.list is copied verbatim into every edition, but the x86
    # editions inherit KDE's apps from kinoite-main while ARM starts from bare
    # fedora-bootc and gets only what build-arm.sh names. That asymmetry shipped:
    # PDF, PostScript and EPUB pointed at okular, which was not in the ARM image
    # at all, and the only check that mentioned it greps build.sh -- so it could
    # only ever describe x86.
    python3 tests/test_mime_handlers.py
    # x86 inherits KDE's desktop from kinoite-main; ARM must ask by name. On the A1 seven
    # capabilities MoOS depends on were missing (RTL, privacy chip, GTK theme, spell check, ALSA).
    python3 tests/test_desktop_parity.py
    # Mo AI's chat texture on a machine with no GPU: MultiEffect draws nothing on the software
    # scene graph, which left stray logos. The runtime half loads the real window offscreen.
    python3 tests/test_moai_doodle_software.py
    # "Set up Android" had NEVER worked: waydroid init needs mandatory OTA
    # channels, MoOS ships no channels config for it to fall back on, and every
    # existing gate read only the source. Proven on the station 2026-09-20 by
    # running it — 2.3 GB downloaded, container up, a real APK installed and the
    # app opened.
    python3 tests/test_android_setup_channels.py
    python3 tests/test_android_runtime_state.py
    python3 tests/test_android_session_service.py
    # A retiring npm endpoint failed three signed builds on 2026-09-19 by
    # returning 400, which reads exactly like a vulnerability. The gate tells
    # "npm answered and it is clean" apart from "npm could not answer", retries
    # the second, and still fails closed — so nobody is tempted by `|| true`.
    python3 tests/test_npm_audit_gate.py
    # The "default is No" promise, exercised against the REAL kdialog on a private
    # X server rather than asserted from source. Skips where Xvfb/xdotool are absent.
    python3 tests/test_app_drop_dialog_runtime.py
    python3 tests/test_store_app_drop_bridge.py
    python3 tests/test_store_app_drop_ui.py
    # Mo Store's pages after Discover load the first time they are shown, so a broken binding on
    # one waits for a person to open it. This walks every page, sheet and shelf of the real window
    # offscreen on fixture data (and the bare catalogue), fails on any QML warning, and proves on
    # a planted copy that it reaches every view file. Skips where the Qt runtime is absent.
    python3 tests/test_mo_store_ui_pages.py
    python3 tests/test_store_native_desktop.py
    python3 tests/test_store_product_identity.py
    python3 tests/test_store_experience_ui.py
    # The Device page told an Oracle A1 owner their CPU was a "MoOS device".
    # Real hardware identity, or an honest Unknown -- never an invented name.
    python3 tests/test_settings_hardware_identity.py
    # A desktop that drifts from its own committed theme must repair itself;
    # the kdeglobals path watch cannot see a wallpaper-only drift.
    python3 tests/test_theme_drift_repair.py
    # Advice is not a fault: Mo AI announced "2 problems" under a warning
    # triangle for two INFO suggestions on a healthy machine.
    python3 tests/test_moai_severity_banner.py
    # Protected app identities and the small-size icon ladder are separate from
    # the monochrome symbolic family and need their own proof.
    python3 tests/test_moos_app_icons.py
    # KDE and GTK windows must put their buttons on the SAME side. KWin said
    # left, GSettings and the portal said right, and half the desktop
    # disagreed with the other half.
    python3 tests/test_window_button_consistency.py
    # Aurorae centres captions between button groups; the balancing spacer keeps them centred.
    python3 tests/test_window_caption_centring.py
    # MoOS's own windows must never take the title bar from KWin: buttons on
    # the left are only safe while the compositor reserves that strip.
    python3 tests/test_first_party_window_frame.py
    # Every name in an Inherits= chain must be a theme the image installs.
    # MoOSUI2 named Papirus-Dark, which Fedora does not ship: 69 failed
    # lookups per boot while the gate on the RPM stayed green.
    python3 tests/test_icon_theme_inheritance.py
    # First-party GTK apps must follow all 16 live KDE schemes, and the remote
    # panel's three-second poll must never run subprocesses on GTK's main loop.
    python3 tests/test_moos_tailscale.py
    python3 tests/test_moos_gtk_runtime.py
    # Recovery is where a broken update sends the user: its target, queued-state
    # copy, and non-blocking Polkit/bootc path belong in the local gate too.
    python3 tests/test_recovery_rollback_target.py
    python3 tests/test_community_packaging.py
    python3 tests/test_installer_timezone_labels.py
    python3 tests/test_update_state_machine.py
    python3 tests/test_support_bundle_redaction.py
    python3 tests/test_rollback_proof_harness.py
    # Owned first-party chrome must resolve to deterministic palette-aware SVGs,
    # never the retired fixed-colour action artwork or a missing icon name.
    python3 tests/test_moos_symbolic_icons.py
    # A person who cannot see the screen must be able to use MoOS. The
    # AT-SPI bus was running with NO screen reader and no speech engine
    # behind it, and QT_ACCESSIBILITY was unset.
    python3 tests/test_moos_accessibility.py
    # Exercise the real GTK/KDE resolver and librsvg raster path at the five
    # supported review sizes; static XML alone cannot catch a blank or clipped glyph.
    python3 tests/test_moos_symbolic_runtime.py
    # Mo AI's hand-drawn controls, modal exits, palette-driven ambient light and
    # every fixed-duration transition must remain keyboard/motion complete.
    python3 tests/test_moos_app_visual_polish.py
    # An Arabic user's terminal must stay legible: the fontconfig rule has to be
    # installed, Kawkab Mono must sit in JetBrains Mono's fallback chain, and
    # every Konsole profile must keep asking for JetBrains Mono by name so the
    # weak accept alias engages instead of detaching the cursive joins.
    python3 tests/test_arabic_terminal_font.py
    python3 tests/test_native_archive.py
    python3 tests/test_meyar_family.py
    # Arabic spell-check must exist in EVERY edition from ONE shared script.
    # ARM shipped 24 English and ZERO Arabic dictionaries because the x86
    # block was copied instead of shared.
    python3 tests/test_webengine_dictionaries.py
    # OpenClaw's state DB needs SQLite 3.51.3+, and Fedora 44's system Node
    # (22.23.1) embeds the broken 3.51.2. The shipped systemd override must keep
    # pinning a SQLite-safe Node on the gateway's PATH, or replies silently drop.
    python3 tests/test_openclaw_nodejs_sqlite.py
    # Per-user Node and the optional NVIDIA edition must never cross CPU families.
    python3 tests/test_openclaw_arch_install.py
    # An `openclaw service install` unit in ~/.config/systemd/user outranks the image's, so
    # ExecStartPre=moai-openclaw-preflight — the entire Mo AI link — silently never runs while
    # the gateway still answers. The retirement only matched the EARLY installer's strings.
    python3 tests/test_openclaw_modern_unit_retire.py
    python3 tests/test_openclaw_idle_mask_migration.py
    python3 tests/test_migration_ledger.py
    python3 tests/test_boot_assessment.py
    python3 tests/test_installer_storage_policy.py
    python3 tests/test_installer_fit_gate.py
    python3 tests/test_moos_horizon2_surfaces.py
    python3 tests/test_island_jobs_privacy.py
    # Producer and consumer of the Island's presence tokens, executed for real.
    python3 tests/test_island_tokens.py
    python3 tests/test_island_touch_target.py
    python3 tests/test_island_compact.py
    python3 tests/test_island_notices.py
    python3 tests/test_desktop_overlay.py
    # The privacy monitor follows one live PipeWire feed: the saving, and that the chip is never wrong.
    python3 tests/test_privacy_monitor_feed.py
    # Mira inside Plasma: her launcher (GPU rule, Dolphin arguments), login unit and its migration,
    # menus, names, and the staged tree the image receives.
    python3 tests/test_mira_kde_integration.py
    # Global shortcuts: X-KDE-Shortcuts + kglobalaccel link, never a stock binding.
    python3 tests/test_moos_shortcuts.py
    # App Drop: install from a file, with real hostile archives and the real sandbox.
    python3 tests/test_app_drop.py
    # Mo Store's web apps, its search runner and its update notifier (docs/MO_STORE.md).
    python3 tests/test_moos_webapp.py
    python3 tests/test_moos_store_krunner.py
    python3 tests/test_moos_store_notify.py
    # A publisher's own signed package unpacked into the home: rpm's version order, pinned
    # downloads, the catalogue's key only, hostile payloads, MoOS's own launcher, atomic update.
    python3 tests/test_moos_vendor_rpm.py
    # The administrator question for a local package, and what a dismissed one prints.
    python3 tests/test_moos_local_rpm_authentication.py
    # The station's pointer tool must keep asking KWin where the pointer is.
    python3 tests/test_station_pointer.py
    # The second desktop server MoOS finds must be one the owner can turn off.
    python3 tests/test_moos_remote_guard.py
    python3 tests/test_search_inline_answers.py
    # The wake receiver is the only way back from an idle gateway. IPv4-only resolution and a
    # pinned-IP fallback keep it alive on a network that blocks Telegram's default address.
    python3 tests/test_moai_wake_telegram_reachability.py
    # Runs the motion gate in a REAL QML engine instead of grepping for it. Skips
    # cleanly where there is no Qt (the CI runner); the string half of the same
    # contract is in verify_user_experience.py and runs everywhere.
    python3 tests/test_moos_motion_gate.py
    python3 tests/test_cloud_private_desktop.py
    python3 tests/test_mo_remote_codec_resend.py
    # The UTM bundle must carry a NoCloud seed (the ARM image has no other
    # user-provisioning path) and generate a per-bundle one-time password —
    # never a shared static one inside the image.
    python3 tests/test_utm_bundle.py
    # The net installer is the only path that writes MoOS to a target disk, and
    # it must stay digest-pinned with cosign verified before bootc install.
    python3 tests/test_utm_installer.py
    python3 artwork/verify_visuals.py
    # The agent contract: .mcp.json and .claude/settings.json are committed, so a
    # pasted API key, an unapproved server, or a quietly deleted deny rule all reach
    # the next agent — and the first of those reaches the public internet.
    python3 tests/test_mcp_config.py
    python3 tests/test_mcp_moos_station.py
    python3 tests/test_desktop_mcp.py
    python3 tests/test_agent_registration.py
    python3 tests/test_workflow_security.py
    # Same gate build.sh runs against the finished image, pointed at the tree that
    # is about to become it. Keeping it here means a drifted catalogue recipe or a
    # dead store route fails in seconds instead of at the end of an image build.
    MOOS_TEST_ROOT=system_files python3 build_files/verify_store_catalog.py
    # MoOS compatibility matrix gate (P4.5): cross-edition, cross-arch, and GPU honesty.
    python3 tests/test_compat_matrix.py
    python3 tests/test_platform_identity.py
    python3 tests/test_baloo_startup.py
    python3 tests/test_power_session.py

# Build the main MoOS image. The base is pinned in the Containerfile on purpose — both
# editions must share it (see the comment there); it is not a build-arg any more.
build: check
    # Pull the reviewed base digest. The generic build uses no NVIDIA stage.
    podman build \
        --cpu-period=100000 --cpu-quota={{ quote(build_cpu_quota) }} \
        --memory={{ quote(build_memory) }} --memory-swap={{ quote(build_memory) }} \
        --jobs={{ quote(build_jobs) }} \
        --pull=always \
        --build-arg IMAGE_NAME={{ image_name }} \
        --build-arg AKMODS_IMAGE=scratch \
        -t {{ image_name }}:latest \
        .

# Build the NVIDIA edition: the SAME base, with the driver layered on from ublue's akmods
# container. (It used to build FROM ghcr.io/ublue-os/kinoite-nvidia:44 — a tag upstream
# abandoned in May, which silently made the "NVIDIA image" ~589 packages older than the
# generic one.) The akmods tag is pinned to the base image's exact kernel: a kmod built for
# a different kernel does not load, and the machine boots to a black screen.
build-nvidia: check
    #!/usr/bin/env bash
    set -euo pipefail
    base="$(python3 scripts/ci/x86-base-ref.py)"
    kernel="$(skopeo inspect "docker://$base" | jq -er '.Labels["ostree.linux"]')"
    echo "base kernel: ${kernel}"
    # `--pull=always` makes the Containerfile's base match the remote label used
    # above; otherwise a stale local base can pair kernel N with akmods N+1.
    podman build \
        --cpu-period=100000 --cpu-quota={{ quote(build_cpu_quota) }} \
        --memory={{ quote(build_memory) }} --memory-swap={{ quote(build_memory) }} \
        --jobs={{ quote(build_jobs) }} \
        --pull=always \
        --build-arg IMAGE_NAME={{ image_name }}-nvidia \
        --build-arg "AKMODS_IMAGE=ghcr.io/ublue-os/akmods-nvidia-open:main-44-${kernel}" \
        -t {{ image_name }}-nvidia:latest \
        .

# Build the CLOUD edition: the same tree, shaped for a VPS.
#
# No NVIDIA (a cloud VM has no card to layer a driver onto), no gaming stack, no
# Android layer; SSH enabled with keys only, a serial console so the provider's
# rescue shows the boot, and KWin effects off because llvmpipe renders on the CPU.
# Deployed with `system-reinstall-bootc` onto a supported x86 VPS. It shares the
# base with the desktop editions on purpose: one identity, one gate suite, one
# signed update train. AArch64 cloud deployment uses the native MoOS ARM image.
build-cloud: check
    podman build \
        --cpu-period=100000 --cpu-quota={{ quote(build_cpu_quota) }} \
        --memory={{ quote(build_memory) }} --memory-swap={{ quote(build_memory) }} \
        --jobs={{ quote(build_jobs) }} \
        --pull=always \
        --build-arg IMAGE_NAME={{ image_name }}-cloud \
        --build-arg AKMODS_IMAGE=scratch \
        -t {{ image_name }}-cloud:latest \
        .

# Re-run the bootc lint against the built image (the Containerfile already
# runs it as the final build stage; this is for ad-hoc re-checks)
lint:
    podman run --rm {{ image_name }}:latest bootc container lint

# One-time per-machine setup for the shared MCP servers (docs/MCP.md).
#
# Three of the four servers in .mcp.json need nothing. The fourth, chrome-devtools,
# needs an actual Chrome binary, and that is the one thing that is not portable:
# `chrome-devtools-mcp` looks for a SYSTEM Chrome at /opt/google/chrome/chrome and
# nowhere else. It does not read PATH, and it does not read CHROME_PATH — both were
# tested. Inside the VS Code flatpak this repo is edited from, /opt belongs to the
# freedesktop SDK runtime and no Chrome is there, so the server starts and then fails
# on the first navigate with "Could not find Google Chrome executable".
#
# Reuse an installed native Chromium or fetch it through Playwright, then pin a stable symlink at
# ~/.cache/moos-mcp/chrome, and point MOOS_CHROME at the symlink. .mcp.json reads
# ${MOOS_CHROME:-/opt/google/chrome/chrome}, so a machine with a normal system Chrome
# needs none of this and this recipe is harmless there.
#
# The variable is written into .claude/settings.local.json, which .gitignore keeps out
# of every commit — it is also where your API keys go. Existing keys are MERGED, never
# overwritten. Restart your Claude Code session afterwards so it re-reads the config.
#
# AND ALSO INTO YOUR SHELL PROFILE, WHICH IS THE HALF THAT ACTUALLY WORKS.
#
# settings.local.json alone was not enough, measured: with MOOS_CHROME present in that
# file AND visible to every command Claude Code ran, the chrome-devtools server still
# died with "Browser was not found at the configured executablePath
# (/opt/google/chrome/chrome)" — the unsubstituted default. `.mcp.json` expansion reads
# the environment the CLI was LAUNCHED with, and the settings `env` block is applied
# after that, so a variable that lives only in settings never reaches the server's argv.
# The profile export is what puts it in the environment before the CLI starts.
mcp-setup:
    #!/usr/bin/env bash
    set -euo pipefail
    command -v npx >/dev/null || { echo "mcp-setup: needs Node.js (npx) on PATH" >&2; exit 1; }

    # Reuse a working native browser, including Playwright's ARM download.
    # A server handshake does not prove its configured browser exists.
    browser_probe() {
        python3 - <<'PY'
    import os, pathlib, shutil, subprocess
    home = pathlib.Path.home()
    candidates = [os.environ.get("MOOS_CHROME"),
                  "/opt/google/chrome/chrome", shutil.which("chromium"),
                  shutil.which("chromium-browser")]
    for pattern in (".cache/ms-playwright/chromium-*/chrome-*/chrome",
                    ".cache/puppeteer/chrome/*/chrome-*/chrome"):
        candidates.extend(str(p) for p in sorted(home.glob(pattern), reverse=True))
    for candidate in candidates:
        if not candidate or not os.access(candidate, os.X_OK):
            continue
        try:
            result = subprocess.run([candidate, "--version"], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            print(pathlib.Path(candidate).resolve())
            break
    PY
    }
    BIN="$(browser_probe)"
    if [ -z "$BIN" ]; then
        echo "==> fetching native Chromium via Playwright (cached after the first run)"
        npx -y playwright@latest install chromium
        BIN="$(browser_probe)"
    fi
    [ -n "$BIN" ] || { echo "mcp-setup: no runnable native Chromium found; set MOOS_CHROME to a working browser" >&2; exit 1; }

    mkdir -p "${HOME}/.cache/moos-mcp"
    ln -sfn "$BIN" "${HOME}/.cache/moos-mcp/chrome"
    echo "==> MOOS_CHROME -> ${HOME}/.cache/moos-mcp/chrome ($("$BIN" --version))"

    mkdir -p .claude
    python3 - "${HOME}/.cache/moos-mcp/chrome" <<'PY'
    import json, pathlib, sys
    path = pathlib.Path(".claude/settings.local.json")
    data = json.loads(path.read_text()) if path.is_file() else {}
    data.setdefault("env", {})["MOOS_CHROME"] = sys.argv[1]
    path.write_text(json.dumps(data, indent=2) + "\n")
    print(f"==> wrote MOOS_CHROME into {path} (gitignored)")
    PY

    echo
    # The half that actually reaches .mcp.json's ${MOOS_CHROME} expansion. Idempotent:
    # the marker's line is rewritten in place rather than appended again on every run.
    PROFILE="${HOME}/.bashrc"
    MARK="# MoOS: browser for the chrome-devtools MCP server (just mcp-setup)"
    LINE="export MOOS_CHROME=\"${HOME}/.cache/moos-mcp/chrome\""
    python3 - "$PROFILE" "$MARK" "$LINE" <<'PY'
    import pathlib, sys
    p, mark, line = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    lines = p.read_text().splitlines() if p.is_file() else []
    if mark in lines:
        i = lines.index(mark)
        # Replace the export that follows the marker, wherever it drifted to.
        j = i + 1
        while j < len(lines) and not lines[j].startswith("export MOOS_CHROME="):
            j += 1
        if j < len(lines):
            lines[j] = line
        else:
            lines.insert(i + 1, line)
        print(f"==> refreshed MOOS_CHROME in {p}")
    else:
        lines += ["", mark, line]
        print(f"==> appended MOOS_CHROME to {p}")
    p.write_text("\n".join(lines) + "\n")
    PY

    echo
    echo "Done. Open a NEW terminal so the profile export is in the environment, THEN restart"
    echo "Claude Code and run /mcp to inspect each server. Restarting the session alone"
    echo "is not enough: .mcp.json expands \${MOOS_CHROME} from the environment the CLI was"
    echo "launched with, not from settings.local.json."
    echo "Image generation additionally needs GEMINI_API_KEY in .claude/settings.local.json;"
    echo "see docs/MCP.md for where to get one. Everything else works with no key."

# Remove locally built MoOS images
clean:
    -podman rmi -f {{ image_name }}:latest {{ image_name }}-nvidia:latest

# MoPlayer is owned by this repository. Its complete source lives in `moplayer/`
# and the image builds that exact tree; no external checkout or branch participates
# in a MoOS build. Refresh only the three immutable-image packaging copies after
# editing their source under moplayer/packaging/moos/.
refresh-moplayer-packaging:
    install -D -m0755 moplayer/packaging/moos/moplayer system_files/usr/bin/moplayer
    install -D -m0644 moplayer/packaging/moos/org.moos.moplayer.desktop \
        system_files/usr/share/applications/org.moos.moplayer.desktop
    install -D -m0644 moplayer/packaging/moos/org.moos.moplayer.metainfo.xml \
        system_files/usr/share/metainfo/org.moos.moplayer.metainfo.xml
    @echo "==> refreshed MoPlayer packaging from the in-tree source"
    @echo "    icons remain owned by artwork/generate_moos_app_icons.py"
