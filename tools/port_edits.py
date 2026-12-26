import re
# Not used by Jarvis Browser: Fury's own launch restrictions.
DROP = r'/(0302-devtools-lock|0303-data-export-lock)'
# Up to that major the patch has nothing to mend: document.lastModified is written there by ICU, whose zone 0080 sets.
GONE = {'fury/0083-last-modified-timezone.patch': 152}
CORE = 'third_party/blink/renderer/core/'
OUTER = """    return %s();
  }

  Page* page = frame->GetPage();
  if (!page)
    return 0;

  ChromeClient& chrome_client = page->GetChromeClient();
"""
TASK = """void Permissions::TaskComplete(
    ScriptPromiseResolver<PermissionStatus>* resolver,
    mojom::blink::PermissionDescriptorPtr descriptor,
    mojom::blink::PermissionStatus result) {
  if (!resolver->GetExecutionContext() ||
      resolver->GetExecutionContext()->IsContextDestroyed())
    return;

"""
# 'instead': N -- up to N the section is never given to `patch`: the same lines stand in several functions of the file, and it found the
# wrong one (tools/check_places.py says where every added line stands). {H0}, {H1}... are what each hunk of the section adds.
EDITS = {
    # Up to 150 outerHeight, outerWidth, screenX and screenY share the context: the window's size was given for its position.
    ('fury/0020-screen-window.patch', CORE + 'frame/local_dom_window.cc'): {'instead': 150, 'try': [[
        ('#include "third_party/blink/renderer/core/frame/local_dom_window.h"\n\n', '#include "third_party/blink/renderer/core/frame/local_dom_window.h"\n\n{H0}'),
        (OUTER % 'innerHeight', OUTER % 'innerHeight' + '{H1}'),
        (OUTER % 'innerWidth', OUTER % 'innerWidth' + '{H2}'),
        ('double LocalDOMWindow::devicePixelRatio() const {\n  if (!GetFrame())\n    return 0.0;\n\n', 'double LocalDOMWindow::devicePixelRatio() const {\n  if (!GetFrame())\n    return 0.0;\n\n{H3}')]]},
    # Before 143 there is no GetClientRectsNoAdjustment: getClientRects works on the quads itself. Noised before the zoom is taken
    # off, as the later versions do, so that it agrees with getBoundingClientRect.
    ('fury/0033-client-rects.patch', CORE + 'dom/element.cc'): {'instead': 142, 'try': [[
        ('#include "third_party/blink/renderer/core/dom/element.h"\n\n', '#include "third_party/blink/renderer/core/dom/element.h"\n\n{H0}'),
        ("""    return MakeGarbageCollected<DOMRectList>();
  }

  LayoutObject* element_layout_object = GetLayoutObject();
  DCHECK(element_layout_object);
  GetDocument().AdjustQuadsForScrollAndAbsoluteZoom(quads,
""", """    return MakeGarbageCollected<DOMRectList>();
  }

  // Sub-pixel and derived from the value itself, so the same element measured
  // twice gives the same answer. The same perturbation, at the same step, as
  // in GetBoundingClientRectNoLifecycleUpdate below, so the two agree.
  uint64_t fury_seed = 0;
  if (fury::GetClientRectsNoiseSeed(&fury_seed)) {
    for (auto& quad : quads) {
      const gfx::RectF rect = quad.BoundingBox();
      quad = gfx::QuadF(
          gfx::RectF(fury::PerturbRectValue(fury_seed, rect.x()),
                     fury::PerturbRectValue(fury_seed, rect.y()),
                     fury::PerturbRectValue(fury_seed, rect.width()),
                     fury::PerturbRectValue(fury_seed, rect.height())));
    }
  }

  LayoutObject* element_layout_object = GetLayoutObject();
  DCHECK(element_layout_object);
  GetDocument().AdjustQuadsForScrollAndAbsoluteZoom(quads,
"""),
        ('  gfx::RectF result = GetBoundingClientRectNoLifecycleUpdateNoAdjustment();\n  if (result == gfx::RectF()) {\n    return result;\n  }\n\n',
         '  gfx::RectF result = GetBoundingClientRectNoLifecycleUpdateNoAdjustment();\n  if (result == gfx::RectF()) {\n    return result;\n  }\n\n{H2}')]]},
    # Up to 148 the state landed in VerifyPermissionsAndReturnStatus. The helper goes right before TaskComplete, its only user.
    ('fury/0090-permissions-consistency.patch', 'third_party/blink/renderer/modules/permissions/permissions.cc'): {'instead': 148, 'try': [[
        ('#include "third_party/blink/renderer/modules/permissions/permissions.h"\n\n', '#include "third_party/blink/renderer/modules/permissions/permissions.h"\n\n{H0}'),
        (TASK, '{H1}' + TASK + '{H2}')]]},
    ('fury/0001-fp-config-plumbing.patch', CORE + 'BUILD.gn'): {'try': [
        [('    ":xml_ffi",\n    "//base",\n    "//components/', '    ":xml_ffi",\n    "//base",\n    "//components/fury",\n    "//components/')],
        [('    ":make_deprecation_info",\n    "//base",\n', '    ":make_deprecation_info",\n    "//base",\n    "//components/fury",\n')]]},
    ('fury/0001-fp-config-plumbing.patch', CORE + 'DEPS'): {'try': [
        [('    "+components/performance_manager/public/mojom/coordination_unit.mojom-blink.h",\n', '{ADDED}    "+components/performance_manager/public/mojom/coordination_unit.mojom-blink.h",\n')]]},
    ('fury/0030-canvas-noise.patch', CORE + 'html/canvas/canvas_rendering_context_host.h'): {'try': [
        [('  bool IsImageBitmapRenderingContext() const;\n\n', '  bool IsImageBitmapRenderingContext() const;\n\n{ADDED}')]]},
    ('fury/0031-webgl-params.patch', 'third_party/blink/renderer/modules/webgl/webgl_rendering_context_base.cc'): {'try': [
        [('#include "third_party/blink/renderer/modules/webgl/webgl_rendering_context_base.h"\n\n', '#include "third_party/blink/renderer/modules/webgl/webgl_rendering_context_base.h"\n\n{ADDED}')]]},
    ('fury/0080-timezone-icu.patch', CORE + 'timezone/timezone_controller.cc'): {'try': [
        [('  // monitor must not use HeapMojoRemote.', '{ADDED}  // monitor must not use HeapMojoRemote.')]]},
    ('fury/0902-no-api-keys-infobar.patch', 'chrome/browser/ui/startup/infobar_utils.cc'): {'try': [
        [(re.compile(r'  if \(!google_apis::HasAPIKeyConfigured\(\)\) \{\n.*?\n  \}\n', re.S), '{ADDED}')]]},
    ('fury/0908-extensions-except-keeps-the-rest.patch', 'chrome/browser/extensions/extension_util.cc'): {'try': [
        [('#include "components/pref_registry/pref_registry_syncable.h"\n', '#include "components/fury/fury_config.h"\n#include "components/pref_registry/pref_registry_syncable.h"\n')]]},
    ("jarvis/0002-host-resolver-rules-from-config.patch", "content/browser/service_host/utility_process_host.cc"): {'try': [
        [("  network_session_configurator::CopyNetworkSwitches(browser_command_line,\n                                                    cmd_line.get());\n", "  network_session_configurator::CopyNetworkSwitches(browser_command_line,\n                                                    cmd_line.get());\n{ADDED}")]]},
    ("jarvis/0002-host-resolver-rules-from-config.patch", "services/network/BUILD.gn"): {'try': [
        [("    \"//components/cookie_config\",\n    \"//components/domain_reliability\",\n", "    \"//components/cookie_config\",\n    \"//components/domain_reliability\",\n{ADDED}")]]},
    ("jarvis/0002-host-resolver-rules-from-config.patch", "services/network/network_context.cc"): {'try': [
        [("#include \"components/domain_reliability/monitor.h\"\n", "#include \"components/domain_reliability/monitor.h\"\n{ADDED}")]]},
    ("fury/0010-navigator-basic.patch", CORE + "execution_context/navigator_base.cc"): {'try': [
        [("String NavigatorBase::platform() const {\n", "String NavigatorBase::platform() const {\n{ADDED}")]]},
    ("fury/0010-navigator-basic.patch", "net/BUILD.gn"): {'try': [
        [("    \":net_deps\",\n", "    \":net_deps\",\n{ADDED}")],
        [("    \":cronet_buildflags\",\n    \":net_deps\",\n", "    \":cronet_buildflags\",\n    \":net_deps\",\n{ADDED}")]]},
    ("fury/0010-navigator-basic.patch", "net/DEPS"): {'try': [
        [("include_rules = [\n", "include_rules = [\n{ADDED}")]]},
    ("fury/0010-navigator-basic.patch", CORE + "frame/navigator_device_memory.cc"): {'try': [
        [("float NavigatorDeviceMemory::deviceMemory() const {\n", "float NavigatorDeviceMemory::deviceMemory() const {\n{ADDED}")]]},
    ("fury/0011-navigator-ua-data.patch", "components/embedder_support/user_agent_utils.cc"): {'try': [
        [("std::string GetUserAgent(\n    UserAgentReductionEnterprisePolicyState user_agent_reduction) {\n", "std::string GetUserAgent(\n    UserAgentReductionEnterprisePolicyState user_agent_reduction) {\n{ADDED}")]]},
    ("fury/0012-navigator-hardware.patch", CORE + "frame/navigator_concurrent_hardware.cc"): {'try': [
        [("#include \"base/system/sys_info.h\"\n", "#include \"base/system/sys_info.h\"\n{INC}"), ("unsigned NavigatorConcurrentHardware::hardwareConcurrency() const {\n", "unsigned NavigatorConcurrentHardware::hardwareConcurrency() const {\n{REST}")]]},
    ("fury/0020-screen-window.patch", CORE + "css/media_values.cc"): {'try': [
        [("int MediaValues::CalculateDeviceWidth(LocalFrame* frame) {\n  DCHECK(frame && frame->View() && frame->GetSettings() && frame->GetPage());\n", "int MediaValues::CalculateDeviceWidth(LocalFrame* frame) {\n  DCHECK(frame && frame->View() && frame->GetSettings() && frame->GetPage());\n  if (const fury::FuryConfig* config = fury::FuryConfig::Get()) {\n    if (std::optional<int> width = config->GetInt(\"screen.width\")) {\n      if (*width > 0) {\n        return *width;\n      }\n    }\n  }\n"), ("int MediaValues::CalculateDeviceHeight(LocalFrame* frame) {\n  DCHECK(frame && frame->View() && frame->GetSettings() && frame->GetPage());\n", "int MediaValues::CalculateDeviceHeight(LocalFrame* frame) {\n  DCHECK(frame && frame->View() && frame->GetSettings() && frame->GetPage());\n  if (const fury::FuryConfig* config = fury::FuryConfig::Get()) {\n    if (std::optional<int> height = config->GetInt(\"screen.height\")) {\n      if (*height > 0) {\n        return *height;\n      }\n    }\n  }\n")]]},
    ("fury/0020-screen-window.patch", CORE + "frame/screen.cc"): {'try': [
        [("  unsigned unknown_color_depth = 24u;\n\n", "  unsigned unknown_color_depth = 24u;\n\n{ADDED}")]]},
    ("fury/0021-scrollbar-width.patch", CORE + "scroll/scrollbar_theme_fluent.cc"): {'try': [
        [("bool ScrollbarThemeFluent::UsesOverlayScrollbars() const {\n", "bool ScrollbarThemeFluent::UsesOverlayScrollbars() const {\n{ADDED}")]]},
    ("fury/0030-canvas-noise.patch", CORE + "html/canvas/html_canvas_element.cc"): {'try': [
        [("            ? IdentifiabilityInputDigest(context_)\n            : 0,\n        intervention_type);\n", "            ? IdentifiabilityInputDigest(context_)\n            : 0,\n        intervention_type);\n{ADDED}")]]},
    ("fury/0030-canvas-noise.patch", CORE + "offscreencanvas/offscreen_canvas.cc"): {'try': [
        [("            ? IdentifiabilityInputDigest(context_)\n            : 0,\n        intervention_type, resolver);\n", "            ? IdentifiabilityInputDigest(context_)\n            : 0,\n        intervention_type, resolver);\n{ADDED}")]]},
    ("fury/0041-speech-voices.patch", "third_party/blink/renderer/modules/speech/speech_synthesis.cc"): {'try': [
        [("  std::ignore = TryEnsureMojomSynthesis();\n  RecordVoicesForIdentifiability();\n", "  std::ignore = TryEnsureMojomSynthesis();\n  RecordVoicesForIdentifiability();\n{ADDED}")]]},
    ("fury/0060-media-devices.patch", "third_party/blink/renderer/modules/mediastream/media_devices.cc"): {'try': [
        [("  RecordEnumeratedDevices(result_tracker->GetScriptState(), media_devices);\n", "{ADDED}  RecordEnumeratedDevices(result_tracker->GetScriptState(), media_devices);\n")]]},
    ("fury/0070-webrtc-policy.patch", "chrome/browser/BUILD.gn"): {'try': [
        [("    \"//components/find_in_page\",\n", "    \"//components/find_in_page\",\n{ADDED}")]]},
    ("fury/0070-webrtc-policy.patch", "chrome/browser/renderer_preferences_util.cc"): {'try': [
        [("#include \"content/public/browser/reduce_accept_language_utils.h\"\n", "{ADDED}#include \"content/public/browser/reduce_accept_language_utils.h\"\n")]]},
    ("fury/0082-geolocation.patch", "chrome/browser/BUILD.gn"): {'try': [
        [("    \"//components/find_in_page\",\n    \"//components/fury\",\n", "    \"//components/find_in_page\",\n    \"//components/fury\",\n{ADDED}")]]},
    ("fury/0110-os-crypt-key.patch", "chrome/browser/BUILD.gn"): {'try': [
        [("    \"//components/find_in_page\",\n    \"//components/fury\",\n", "    \"//components/find_in_page\",\n    \"//components/fury\",\n{ADDED}")]]},
    ("fury/0082-geolocation.patch", "chrome/browser/chrome_content_browser_client.cc"): {'try': [
        [("#include \"chrome/installer/util/google_update_settings.h\"\n", "#include \"chrome/installer/util/google_update_settings.h\"\n{ADDED}")]]},
    ("fury/0300-remove-cdc-vars.patch", CORE + "frame/navigator.cc"): {'try': [
        [("#include \"third_party/blink/renderer/core/frame/navigator.h\"\n\n", "#include \"third_party/blink/renderer/core/frame/navigator.h\"\n\n{ADDED}")]]},
    ("jarvis/0004-window-app-id.patch", "chrome/browser/BUILD.gn"): {'try': [
        [("      \"//components/crash/core/app\",\n      \"//components/crash/core/app:crash_export_thunk_include\",\n", "      \"//components/crash/core/app\",\n      \"//components/crash/core/app:crash_export_thunk_include\",\n{ADDED}")]]},
    # Before 143 the controller has no lock and UpdateLocale is a function of its file, not a member.
    ('fury/0081-intl-locale.patch', CORE + 'inspector/locale_controller.cc'): {
        'sub': [('        base::AutoLock locker(instance().lock_);\n', ''), ('instance().UpdateLocale(id)', 'UpdateLocale(id)')],
        'try': [[('String LocaleController::SetLocaleOverride(const String& locale) {\n', '{ADDED}String LocaleController::SetLocaleOverride(const String& locale) {\n')]]},
    ('fury/0130-mobile-mode.patch', 'chrome/browser/chrome_content_browser_client.cc'): {'try': [
        [('IsOnboardingWebContents(web_contents);\n#endif\n}\n', 'IsOnboardingWebContents(web_contents);\n#endif\n{ADDED}}\n')]]},
    ('fury/0132-mobile-touch.patch', 'components/input/render_widget_host_input_event_router.cc'): {'try': [
        [('  if (event->IsTargetViewport()) {\n    root_view->ProcessGestureEvent(*event, latency);\n', '{ADDED}  if (event->IsTargetViewport()) {\n    root_view->ProcessGestureEvent(*event, latency);\n')]]},
    # 154 compiles that file inside chrome/browser/ui itself, which has the dependency: nothing to add here.
    ('fury/0904-windows-profile-name.patch', 'chrome/browser/ui/views/frame/BUILD.gn'): {'try': [[]]},
}
# (patch or None for every one, the last major it holds for, file or None for every file of the patch, was, now): what landed, but names
# something that version calls otherwise.
RENAMES = [
    # Up to 148 the callback is given the bare status, not PermissionStatusWithDetailsPtr. Our two lines only: 148 itself reads
    # result->status in other functions of the file.
    ('fury/0090-permissions-consistency.patch', 148, 'third_party/blink/renderer/modules/permissions/permissions.cc',
     '  if (result->status == mojom::blink::PermissionStatus::ASK) {\n    if (const fury::', '  if (result == mojom::blink::PermissionStatus::ASK) {\n    if (const fury::'),
    ('fury/0090-permissions-consistency.patch', 148, 'third_party/blink/renderer/modules/permissions/permissions.cc', 'result->status = *status;', 'result = *status;'),
    # permission.mojom renamed it in 146.
    ('fury/0090-permissions-consistency.patch', 145, 'third_party/blink/renderer/modules/permissions/permissions.cc', 'PermissionName::PERSISTENT_STORAGE', 'PermissionName::DURABLE_STORAGE'),
    (None, 147, None, 'String::FromUtf8(', 'String::FromUTF8('),
    ('fury/0001-fp-config-plumbing.patch', 146, 'content/browser/child_process_launcher_helper.cc',
     """  base::shared_memory::SharedMemorySwitch shared_memory_switch(
      fury::switches::kFingerprintHandle, 'fury', kFuryFingerprintDescriptor);
  shared_memory_switch.AddToLaunchParameters(region, &command_line,
                                             launch_options);
  TransferSharedMemorySwitchDescriptor(shared_memory_switch, files_to_register);
""",
     """  // Before 147 there is no SharedMemorySwitch, and a POSIX build passes a
  // descriptor besides. These cores are built for Windows only.
  base::shared_memory::AddToLaunchParameters(
      fury::switches::kFingerprintHandle, region, &command_line,
      launch_options);
"""),
    # As Fury's own series for 150 has it: true, or the stores that ask with kEncryptSyncCompat keep the machine's key.
    ('fury/0110-os-crypt-key.patch', 150, 'components/fury/key_provider/fury_key_provider.h',
     '  bool UseForEncryption() override;\n', '  bool UseForEncryption() override;\n  bool IsCompatibleWithOsCryptSync() override;\n'),
    ('fury/0110-os-crypt-key.patch', 150, 'components/fury/key_provider/fury_key_provider.cc',
     'bool FuryKeyProvider::UseForEncryption() {', """bool FuryKeyProvider::IsCompatibleWithOsCryptSync() {
  // False would leave the stores that ask with Option::kEncryptSyncCompat on
  // the machine's own key.
  return true;
}

bool FuryKeyProvider::UseForEncryption() {"""),
    # The controller has no lock before 144.
    ('fury/0080-timezone-icu.patch', 143, CORE + 'timezone/timezone_controller.cc', '        base::AutoLock locker(instance().lock_);\n', ''),
    # Until 155 kMobile itself turns <meta viewport> on (DevToolsEmulator::EnableMobileEmulation); the flag of its own came with 155.
    ('fury/0131-mobile-screen.patch', 154, CORE + 'frame/web_frame_widget_impl.cc', '  params.force_viewport_meta = true;\n', ''),
]
