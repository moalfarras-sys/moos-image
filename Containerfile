# =============================================================================
# MoOS Containerfile — builds the MoOS bootc/OCI image
# =============================================================================
# Modeled on ublue-os/image-template conventions:
#   https://github.com/ublue-os/image-template
#
# Current image scope:
#   - Base: ghcr.io/ublue-os/kinoite-main:44 (Fedora Atomic + Plasma)
#   - Complete MoOS identity and Nova desktop/boot/install experience
#   - MoOS system applications, local-first Mo AI and compatibility tooling
#   - Automatic atomic/Flatpak updates and guarded rollback
#
# NVIDIA variant: build with
#   podman build --build-arg IMAGE_NAME=moos-nvidia \
#     --build-arg AKMODS_IMAGE=ghcr.io/ublue-os/akmods-nvidia-open:main-44-<kver> \
#     -t moos-nvidia:latest .
# =============================================================================

# BOTH editions build from the SAME base. This is deliberately NOT a build-arg.
#
# moos-nvidia used to build FROM ghcr.io/ublue-os/kinoite-nvidia:44, selected by a BASE_IMAGE
# arg. That tag is dead upstream — its last build was 2026-05-27 on kernel 7.0.9, while
# kinoite-main:44 is rebuilt daily (7.1.3 as of this commit). So the "NVIDIA image" was really
# a six-week-old system that happened to contain NVIDIA: ~589 packages behind the generic
# edition, on an older kernel. rpm-ostree said exactly that on every boot.
#
# A shared base is not a knob, it is the invariant that keeps the two editions from silently
# drifting apart, so it is pinned here rather than passed in. The driver is layered on top the
# way Bazzite/Bluefin do it: ublue publishes an akmods container per (kernel, driver) pair and
# ships its own installer inside it. Same base, same kernel, zero downgrades — the only
# difference between the editions is the driver.
#
# (A BASE_IMAGE build-arg passed by an older caller is simply unused; buildah warns and moves
# on. Nothing can quietly reintroduce a divergent base.)
# The akmods container: kmod-nvidia built against a specific kernel, plus the matching
# userspace driver.
#
# The kmod and the kernel MUST agree — a module built for another kernel does not load, and
# the machine boots to a black screen. This floating tag tracks the same kernel ublue builds
# kinoite-main against, and build.sh refuses to continue if the two ever disagree, so a drift
# fails the build loudly instead of shipping an unbootable image. Callers that can resolve the
# base image's exact kernel (CI, the Justfile) should pin the exact tag instead.
#
# Declared BEFORE the first FROM on purpose: an ARG used in a FROM must be in the global
# scope. Declared after it, it belongs to that stage, `FROM ${AKMODS_IMAGE}` expands to
# nothing, and buildah fails with "no FROM statement found".
ARG AKMODS_IMAGE=ghcr.io/ublue-os/akmods-nvidia-open:main-44-x86_64

FROM ghcr.io/ublue-os/kinoite-main@sha256:ced7919b83fa6b926d9e50ab7760da014719686d8588f8b66d6b3dd368b6e9aa AS base

# Reviewed native stable Plasma for the three x86 editions. The source/key/NVR
# checks and later seam/logout/identity gates refuse drift; ARM keeps its own
# native package lane until a complete stable source build is qualified.
COPY build_files/plasma_stable/ /moos-plasma-compose/
COPY build_files/finalize_canary_base.py build_files/finalize_image_state.py /moos-plasma-compose/
RUN python3 /moos-plasma-compose/compose.py \
    && if [ -d /var/lib/rpm-state ]; then find /var/lib/rpm-state -mindepth 1 -maxdepth 1 -print -exec rm -rf {} +; fi \
    && ostree container commit \
    && python3 /moos-plasma-compose/finalize_canary_base.py \
    && rm -rf /moos-plasma-compose

# -----------------------------------------------------------------------------
# Stage "ctx": build scripts live here and are bind-mounted (NOT copied) into
# the final image at /ctx during the RUN below — the image-template convention.
# This keeps build-only scripts out of the shipped OS image.
# -----------------------------------------------------------------------------
FROM scratch AS ctx
COPY build_files /
COPY tests/qml/motion-review.qml /motion-review.qml
COPY tests/test_island_touch_target.py /test_island_touch_target.py
COPY tests/test_moos_keyboard_touchbar.py /test_moos_keyboard_touchbar.py
COPY tests/test_wallet_preference.py /test_wallet_preference.py
COPY tests/test_flatpak_transaction_signals.py /test_flatpak_transaction_signals.py
# Mira's still-face probe: build.sh draws the image's own /usr/lib/mira/app with it. It is her
# test file (the mira-build stage runs the same probe as a suite), never shipped.
COPY mira/test_visual_tier.py /mira/test_visual_tier.py

# Native participation is one small, dependency-free client package. The Oracle
# server, operator tooling and test SDK never enter the desktop image.
FROM base AS community-build
COPY community/ /src/community/
RUN python3 -B /src/community/stage_client.py /src/community /out/community

# P5.8/P2: exact vendor Plasma rebuild; native logout and reviewed tray presentation.
FROM base AS plasma-logout-build
RUN dnf5 -y install --setopt=install_weak_deps=False gcc-c++ rpm-build cpio patch \
    'dnf5-command(builddep)' python3 curl plasma-workspace
COPY build_files/plasma_logout/build.sh build_files/plasma_logout/logout-transaction.patch build_files/plasma_logout/rpms.py build_files/plasma_logout/sources.json /src/
COPY build_files/plasma_logout/prepare_control_center.py /src/
COPY build_files/plasma_logout/control-center/ /src/control-center/
RUN bash /src/build.sh prepare
RUN bash /src/build.sh compile
COPY build_files/plasma_logout/rpms.py build_files/plasma_logout/native-proof.cpp build_files/plasma_logout/native-proof.sh /src/
RUN dnf5 -y install --setopt=install_weak_deps=False dbus-daemon \
    && python3 /src/rpms.py collect /work/plasma-logout-rpmbuild/RPMS /out \
    && bash /src/native-proof.sh

# V3 login: exact vendor frontend rebuild; SDK and regression evidence never ship.
FROM base AS plasma-login-build
RUN dnf5 -y install --setopt=install_weak_deps=False gcc-c++ rpm-build cpio patch \
    'dnf5-command(builddep)' kf6-rpm-macros python3 python3-pyside6 curl
COPY build_files/plasma_login/ /src/build_files/plasma_login/
COPY build_files/configure_fingerprint_login.py build_files/build.sh /src/build_files/
COPY tests/test_greeter_autofingerprint.py tests/test_fingerprint_login.py /src/tests/
RUN bash /src/build_files/plasma_login/build.sh prepare
RUN bash /src/build_files/plasma_login/build.sh compile

# P0/P5.8: Qt's reviewed item-view lifetime backport, with the original spec.
FROM base AS qtquick-build
# This is a native SDK. An unqualified request can select an older i686 Qt
# beside the composed x86_64 runtime and fail RPM's shared-tool checks.
RUN qtquick_arch="$(rpm --eval '%{_arch}')" \
    && dnf5 -y install --setopt=install_weak_deps=False gcc-c++ rpm-build cpio patch \
        'dnf5-command(builddep)' python3 curl \
        "qt6-qtdeclarative.${qtquick_arch}" "qt6-qtdeclarative-devel.${qtquick_arch}"
COPY build_files/qtquick/ /src/build_files/qtquick/
RUN bash /src/build_files/qtquick/build.sh prepare
RUN bash /src/build_files/qtquick/build.sh compile

# P0.7: native vendor RPM rebuild; SDK and regression evidence never ship.
FROM base AS plymouth-build
RUN dnf5 -y install --setopt=install_weak_deps=False gcc libasan rpm-build cpio patch \
    'dnf5-command(builddep)' python3 plymouth-core-libs
COPY build_files/build_plymouth_fix.sh build_files/plymouth_rpms.py /src/
COPY build_files/plymouth/frame-lifetime.patch /src/frame-lifetime.patch
COPY build_files/plymouth/frame-lifetime-native.c /src/frame-lifetime-native.c
COPY build_files/verify_plymouth_package.py /src/verify_plymouth_package.py
COPY scripts/review/plymouth-frame-lifetime.py /src/plymouth-frame-lifetime.py
RUN bash /src/build_plymouth_fix.sh
COPY build_files/plymouth/script-parser.c build_files/verify_plymouth_script.py /src/
COPY system_files/usr/share/plymouth/themes/moos/moos.script /src/moos.script
RUN python3 /src/verify_plymouth_script.py

# -----------------------------------------------------------------------------
# Stage "akmods": ublue's NVIDIA kmod + driver RPMs, bind-mounted (not copied) at
# /akmods during the build. The generic edition mounts it and never reads it —
# build.sh only touches it when IMAGE_NAME is moos-nvidia, so nothing NVIDIA ever
# lands in the generic image.
# -----------------------------------------------------------------------------
FROM ${AKMODS_IMAGE} AS akmods

# Build Mo Remote from source. The final MoOS image receives only the
# self-contained runtime, not the SDK or build caches.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS moremote-build
WORKDIR /src
COPY moremote/ ./
# Run the agent's own unit tests here, where the SDK already lives — the CI
# "Repo gates" job strips dotnet to free disk, so this stage is the only place
# they can run on every build. They cover the coordinate mapper, the input
# sequence guard (replay/reorder defence) and the ASCII-only keysym / Arabic-
# via-clipboard split — the input path, i.e. the security-relevant half. The
# suite was orphaned: nothing ran it, so a stale assertion crashed it (exit 134)
# and silently stopped covering the Unicode tests. Gating it here means the next
# regression fails the image build instead of shipping.
RUN dotnet run --project tests/MoRemote.Tests -c Release --nologo
RUN dotnet run --project tests/MoRemote.Linux.Input.Tests -c Release --nologo
RUN dotnet run --project tests/MoRemote.Stream.Tests -c Release --nologo
RUN dotnet run --project tests/MoRemote.Startup.Tests -c Release --nologo
RUN dotnet publish agent-linux/MoRemoteLinux.csproj -c Release -r linux-x64 \
    --self-contained true -o /out

# -----------------------------------------------------------------------------
# Build MoPlayer from source — same pattern as Mo Remote above: the SDK and the
# build tree stay in this stage, and the final image receives only the ~40 MB
# Flutter bundle.
#
# The builder is **Fedora 44**, and that is not incidental. MoPlayer links the
# system's libmpv (`mpv-libs`, which the image already ships for haruna) rather
# than bundling a codec stack of its own — that is the entire reason a video
# player is allowed into the image at all. A binary compiled against Ubuntu's
# libmpv and glibc, then dropped into a Fedora /usr, is a coin flip on a symbol
# version; built against the same Fedora the image is made of, it is not.
#
# Only the *headers* (mpv-libs-devel) are needed here. The library itself is the
# one already in the image, and nothing from this stage but the bundle ships.
FROM registry.fedoraproject.org/fedora:44 AS moplayer-build
ARG FLUTTER_VERSION=3.47.4
RUN packages="clang cmake ninja-build pkgconf-pkg-config \
        gtk3-devel mpv-libs-devel \
        xz zip unzip git curl file which findutils" \
    && if ! dnf -y install --setopt=install_weak_deps=False ${packages}; then \
        # During a repository compose, a mirror can briefly publish the new
        # repomd.xml while its referenced zchunk files are still absent. Keep
        # the signed mirror path as the first choice, then retry this build-only
        # SDK stage against the official signed origin instead of failing on a
        # stale mirror snapshot. Nothing from the repo configuration ships.
        dnf clean all \
        && dnf -y --disablerepo=updates \
            --repofrompath=updates-direct,https://dl.fedoraproject.org/pub/fedora/linux/updates/44/Everything/x86_64/ \
            --setopt=updates-direct.gpgcheck=1 \
            --setopt=updates-direct.gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-44-x86_64 \
            install --setopt=install_weak_deps=False ${packages}; \
    fi \
    && dnf clean all
RUN curl -fL --retry 5 --retry-all-errors --retry-delay 2 --connect-timeout 30 \
        -o /tmp/flutter.tar.xz \
        "https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_${FLUTTER_VERSION}-stable.tar.xz" \
    && tar -xJf /tmp/flutter.tar.xz -C /opt \
    && rm -f /tmp/flutter.tar.xz
ENV PATH="/opt/flutter/bin:${PATH}"
# The SDK is a git checkout owned by another uid inside the container; without
# this, every flutter command stops to complain about "dubious ownership".
RUN git config --global --add safe.directory /opt/flutter \
    && flutter config --no-analytics --enable-linux-desktop >/dev/null \
    && flutter --version
WORKDIR /src
COPY moplayer/ ./
RUN flutter pub get \
    && flutter analyze --no-fatal-infos \
    && flutter test \
    && flutter build linux --release \
    && mkdir -p /out \
    && cp -r build/linux/x64/release/bundle/. /out/
# A bundle that cannot find its own libraries is a black window, and it fails at
# *run* time, on the user's machine, after the image has shipped. Catch it here.
RUN test -x /out/moplayer \
    && test -f /out/data/icudtl.dat \
    && test -d /out/data/flutter_assets \
    || { echo "GATE FAIL: the MoPlayer bundle is incomplete"; exit 1; }

# -----------------------------------------------------------------------------
# Mira — the MoOS assistant (Mo AI's app, with Mo AI's services as her executor).
#
# Built FROM the image's own base, like qmlshell-build, so her tests run against exactly the
# Python and Qt the image ships. Fedora provides PySide6, numpy and the common libraries (the
# final image installs the same RPMs in build.sh). The packages Fedora 44 lacks or ships too old
# (google-genai for Gemini Live, aioesphomeapi for the Echo, protobuf 7, and the free-standing
# QR encoder) come from mira/packaging/requirements.lock: exact versions, sha256-pinned wheels,
# no dependency resolution. The final image receives only the runtime tree and those packages,
# never pip or the tests (nor the scripts, man pages, benchmarks and examples two wheels carry at
# the top level, where they would sit on Mira's import path).
# -----------------------------------------------------------------------------
FROM base AS mira-build
RUN dnf5 -y install --setopt=install_weak_deps=False python3-pip python3-pyside6 python3-numpy \
        python3-jeepney python3-httpx python3-websockets python3-requests python3-cryptography \
        plasma-integration kf6-kirigami dbus-daemon \
    && dnf5 clean all
WORKDIR /src/mira
COPY mira/ ./
# Mira consumes the same native material/motion module as the installed shell.
# Declare that dependency in the clean SDK and staged-copy probes too.
COPY system_files/usr/lib64/qt6/qml/org/moos/ui/ /src/system_files/usr/lib64/qt6/qml/org/moos/ui/
COPY system_files/usr/share/color-schemes/MoOSUI2Aurora*.colors /src/system_files/usr/share/color-schemes/
COPY system_files/usr/share/fonts/meyar/ /src/system_files/usr/share/fonts/meyar/
ENV QML_IMPORT_PATH=/src/system_files/usr/lib64/qt6/qml
# Mo AI's tool schemas and the settings registry they read, at their tree layout: Mira declares
# whatever the image declares, and her tests check exactly that set.
COPY system_files/usr/lib/moai/moai_tool_schemas.py /src/system_files/usr/lib/moai/moai_tool_schemas.py
COPY system_files/usr/lib/moos/moos_settings_destinations.py /src/system_files/usr/lib/moos/moos_settings_destinations.py
COPY system_files/usr/share/moos/settings-destinations.json /src/system_files/usr/share/moos/settings-destinations.json
RUN python3 -m pip install --no-cache-dir --disable-pip-version-check --no-input --require-hashes \
        --no-deps --only-binary=:all: --no-compile --target /out/site -r packaging/requirements.lock \
    && rm -rf /out/site/bin /out/site/share /out/site/bench /out/site/examples
# Her own suites, with nothing of this build's HOME or session to reach: the brain, the tools and
# owner cards, the controller, every QML file against the controller's routes, the phone, the
# desktop tools, the voice path's audio arithmetic, the visual tier (how still she stays where she
# is drawn without a GPU, and that her still face is drawn there), her place in Plasma (Dolphin's
# arguments, the login switch, the D-Bus door), the agent approvals, the chat history, the moos://
# routes she may open and each page of her window. Containerfile.arm runs the same list;
# tests/test_moos_arm.py keeps the two from drifting apart. (test_local_wake needs the wake
# trainer's packages, which the image does not carry.)
# PySide/Qt leaves process-global state behind between modules.  Running the whole suite in one
# interpreter eventually crashed the native ARM builder during Qt teardown, before unittest could
# print which module failed.  Keep every module fail-closed, but give each one a fresh Qt process.
RUN mkdir -p /tmp/mira-home/.cache \
    && export HOME=/tmp/mira-home PYTHONPATH=/out/site PYTHONDONTWRITEBYTECODE=1 \
        QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
    && for module in \
        test_tools test_brain test_controller test_qml test_mira_combo test_companion_qr test_native_appearance test_native_reading_states test_companion test_systools \
        test_live_voice_local test_live_voice_config test_desk_voice test_audio_devices test_mira_memory test_group_lights test_moai_agent_link test_visual_tier test_initial_language \
        test_kde_integration test_inbox test_chat_ui test_moos_routes test_page_pc test_page_apps \
        test_page_system test_page_workbench test_page_connect test_page_brain \
        test_lumen test_lumen_hue test_lumen_sync test_homehub test_homesetup test_page_lumen; do \
        if python3 -X faulthandler -s -m unittest -v "$module"; then :; else \
            status=$?; echo "Mira suite $module exited with status $status" >&2; exit "$status"; \
        fi; \
    done \
    && MIRA_NATIVE_KDE_PROOF=1 python3 -X faulthandler -s -m unittest -v test_native_appearance test_native_reading_states
# Her tree as the image receives it, proved from the staged copy itself and never from /src/mira,
# which holds files the stage can forget (it once shipped without pages/, every suite green). Every
# page module must import from it; then her window must open with a clean log, and her face must be
# drawn on the software scene graph (a cloud server or VM without a GPU gets that one). The log is
# written to a file and searched there: a QML warning, a page that failed to import (the controller
# prints «Mira pages:») or a traceback is a window that opened broken, which an exit status of 0
# and a non-empty PNG cannot see. build.sh repeats all three on the image.
RUN set -eu; \
    sh packaging/stage.sh /src/mira /out/app; \
    cd /out/app; \
    export HOME=/tmp/mira-home PYTHONPATH=/out/site PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen; \
    python3 -s -c 'import pages, chat_ui, kde_integration; missing = sorted({n for n, _ in pages.PAGES} - {m.__name__.rpartition(".")[2] for m in pages.modules()}); assert not missing, "page modules that do not import from the staged tree: %s" % missing' \
        || { echo "GATE FAIL: the staged Mira cannot import her pages"; exit 1; }; \
    MIRA_TEST_MODE=1 MIRA_INSTANCE=mira-build timeout 25 python3 -s app.py --capture=/tmp/mira-shot.png \
        --capture-delay=3000 >/tmp/mira-smoke.log 2>&1 \
        || { cat /tmp/mira-smoke.log; echo "GATE FAIL: the staged Mira did not open her window"; exit 1; }; \
    cat /tmp/mira-smoke.log; \
    test -s /tmp/mira-shot.png || { echo "GATE FAIL: the staged Mira saved no capture"; exit 1; }; \
    if grep -nE '^Mira pages:|\.qml:[0-9]+:([0-9]+:)? |ReferenceError|TypeError|Unable to assign|^Traceback ' \
            /tmp/mira-smoke.log; then \
        echo "GATE FAIL: the staged Mira opened with the faults above"; exit 1; \
    fi; \
    python3 -s /src/mira/test_visual_tier.py --face-probe /out/app \
        || { echo "GATE FAIL: the staged Mira draws no face on the software scene graph"; exit 1; }

# -----------------------------------------------------------------------------
# Build moos-qml-shell — the ONE C++ binary MoOS compiles itself (the QML host
# that gives every pure-QML app a real Wayland app_id; see build_moos_qml_shell.sh).
# Compiling it HERE, in a throwaway stage, is what keeps the C++ toolchain out of
# the shipped image: it used to be compiled inside build.sh, and the compiler
# kept leaking back in via qt6-qtdeclarative-devel → qt6-qtbase-devel →
# qt6-rpm-macros → gcc-c++. The final image receives ONLY the single stripped
# binary via the COPY --from below — never the compiler that built it.
#
# Built FROM the same base (not a bare fedora image) so the linked Qt6/KF6
# sonames are exactly the versions the shipped image carries — the same reason
# moplayer-build uses Fedora 44 rather than some other distro's libs.
# -----------------------------------------------------------------------------
FROM base AS qmlshell-build
COPY --from=ctx /moos-qml-shell.cpp /src/moos-qml-shell.cpp
COPY --from=ctx /build_moos_qml_shell.sh /src/build_moos_qml_shell.sh
COPY moos-settings-kcm/ /src/moos-settings-kcm/
RUN dnf5 -y install gcc-c++ qt6-qtbase-devel qt6-qtdeclarative-devel \
        kf6-kdbusaddons-devel kf6-kwindowsystem-devel \
        cmake extra-cmake-modules kf6-kcmutils-devel kf6-ki18n-devel kf6-kcolorscheme-devel kf6-kiconthemes-devel \
        libplasma-devel python3 python3-gobject-base python3-pillow accountsservice \
    && bash /src/build_moos_qml_shell.sh /src/moos-qml-shell.cpp /out/moos-qml-shell \
    && cmake -S /src/moos-settings-kcm -B /src/moos-settings-kcm-build \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DMOOS_KCM_CONTRACT_CHECK=ON \
    && cmake --build /src/moos-settings-kcm-build --parallel 2 \
    && DESTDIR=/out/kcm cmake --install /src/moos-settings-kcm-build

# Read-only kernel diagnostics. Compile and test natively, ship only the executable.
# Reuse the native compiler and glibc headers from the existing Qt build.
# Keep the Cargo environment in a sibling of kcm-contract, never its parent.
FROM qmlshell-build AS mokernel-build
RUN dnf5 -y install --setopt=install_weak_deps=False cargo rust
WORKDIR /src/native
# The atomic base can have a dangling /root symlink. Even frozen Cargo
# needs a writable package-cache lock. Neither directory enters the final image.
ENV HOME=/tmp/moos-builder CARGO_HOME=/tmp/moos-builder/cargo
COPY native/Cargo.toml native/Cargo.lock ./
COPY native/mokernel/ mokernel/
RUN cargo test --frozen --workspace \
    && cargo build --frozen --workspace --release \
    && install -Dm755 target/release/moos-kernel-status /out/moos-kernel-status

# The status contract, EXECUTED before the modules may enter the image. The real status
# helper publishes in a private runtime directory; the C++ contract every module compiles
# in (moos-settings-contract-check, built above from the same source and never installed)
# must accept that document and refuse each broken copy with the reason the pages show.
# The helper, its modules and their data sit at their image paths in this throwaway stage.
FROM qmlshell-build AS kcm-contract
# The private native appearance journey needs its own bus and KDE platform
# owners. Declare them here; a desktop base can otherwise hide missing inputs.
RUN dnf5 -y install --setopt=install_weak_deps=False \
        dbus-daemon plasma-integration kf6-qqc2-desktop-style
COPY system_files/usr/libexec/moos-settings-status /usr/libexec/moos-settings-status
COPY system_files/usr/lib/moos/ /usr/lib/moos/
COPY system_files/usr/share/moos/*.json /usr/share/moos/
COPY system_files/usr/share/moos/theme-profiles.tsv /usr/share/moos/theme-profiles.tsv
COPY system_files/usr/share/color-schemes/ /usr/share/color-schemes/
COPY system_files/usr/share/plasma/desktoptheme/ /usr/share/plasma/desktoptheme/
COPY system_files/usr/lib64/qt6/qml/org/moos/ui/ /usr/lib64/qt6/qml/org/moos/ui/
COPY system_files/usr/share/icons/ /usr/share/icons/
COPY system_files/usr/share/dbus-1/interfaces/org.moos.Accounts.Appearance.xml /usr/share/dbus-1/interfaces/
COPY system_files/usr/share/accountsservice/interfaces/ /usr/share/accountsservice/interfaces/
COPY system_files/usr/libexec/moos-session-appearance /usr/libexec/moos-session-appearance
COPY tests/native_session_appearance.py /src/native_session_appearance.py
COPY --from=ctx /verify_session_appearance.py /src/verify_session_appearance.py
RUN /src/moos-settings-kcm-build/bin/moos-settings-query-check \
    && python3 /src/moos-settings-kcm/tools/check_status_contract.py \
        /src/moos-settings-kcm-build/bin/moos-settings-contract-check \
        /usr/libexec/moos-settings-status /src/moos-settings-kcm/src/moosbackend.cpp \
    && QT_QPA_PLATFORM=offscreen /src/moos-settings-kcm-build/bin/moos-appearance-contract-check /usr/share/moos/theme-profiles.tsv \
    && MOOS_APPEARANCE_PROOF=/out/kcm/usr/share/moos/appearance-native-proof.json \
       python3 /src/verify_session_appearance.py --fixture /src/native_session_appearance.py \
        /src/moos-settings-kcm-build/bin/moos-appearance-contract-check /out/kcm/usr/lib64/qt6/qml

# -----------------------------------------------------------------------------
# Main image — the shared base pinned at the top of this file.
# -----------------------------------------------------------------------------
FROM base

# IMAGE_NAME (moos | moos-nvidia) so build.sh can bake the matching install ref
# into the Anaconda kickstart — a moos-nvidia image must deploy moos-nvidia, not
# moos (installing the wrong edition is what forced the user's manual bootc
# switch that bricked the machine). Passed as a build-arg by build.yml's matrix.
ARG IMAGE_NAME=moos

LABEL org.opencontainers.image.title="MoOS" \
      org.opencontainers.image.description="MoOS — atomic desktop with the MoOS UI Liquid Glass experience" \
      org.opencontainers.image.vendor="Moalfarras" \
      org.opencontainers.image.source="https://github.com/moalfarras-sys/moos-image"

# System files are copied verbatim onto / of the image. This tree contains the
# MoOS identity, Nova desktop/login/boot themes, applications, service units,
# and boot/install configuration. build_files/build.sh performs the package-
# dependent wiring and final validation.
# Install the reviewed vendor packages BEFORE the authoritative MoOS overlay;
# workspace-common owns the session picker and otherwise restores upstream bytes.
# The helper excludes kernel packages in this transaction; build.sh retains its
# existing base-kernel freeze for every later transaction.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=plasma-logout-build,source=/out,target=/plasma-logout-rpms \
    --mount=type=cache,sharing=locked,dst=/var/cache \
    --mount=type=cache,sharing=locked,dst=/var/log \
    python3 /ctx/plasma_logout/rpms.py install /plasma-logout-rpms
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=plasma-login-build,source=/out,target=/plasma-login-rpms \
    --mount=type=cache,sharing=locked,dst=/var/cache \
    --mount=type=cache,sharing=locked,dst=/var/log \
    if [ "$IMAGE_NAME" != moos-cloud ]; then python3 /ctx/plasma_login/rpms.py install /plasma-login-rpms; fi
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=qtquick-build,source=/out/qtquick,target=/qtquick-rpms \
    --mount=type=cache,sharing=locked,dst=/var/cache \
    --mount=type=cache,sharing=locked,dst=/var/log \
    python3 /ctx/qtquick/rpms.py install /qtquick-rpms
# Exact native V3 transport backport. This additive RPM preserves the vendor
# kernel/module and verifies its own module signature; key enrollment and real
# sensor operation remain native acceptance requirements, never image claims.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    if [ "$IMAGE_NAME" != moos-cloud ]; then \
        MOOS_SENSOR_COMPOSE=1 python3 /ctx/smocf05/admit.py compose \
            /ctx/smocf05/kmod-moos-smocf05-7.3.4-200.1.moos1.fc44.x86_64.rpm; \
    fi
COPY system_files/ /
COPY --from=mokernel-build /out/moos-kernel-status /usr/libexec/moos-kernel-status
COPY --from=moremote-build /out/ /usr/lib/mo-remote/
# Keep the vendored app's standalone icon byte-identical to MoOS's new
# moos-pc-remote master. The complete hicolor family and scalable SVG already
# arrived with system_files; this copy proves the vendored source did not drift.
COPY moremote/Logo.png /usr/share/icons/hicolor/512x512/apps/moos-pc-remote.png

# MoPlayer's Flutter bundle: one ELF binary plus the data/ directory it must sit
# beside. /usr/lib/moplayer, and *not* /usr/share/moos/apps/ — build.sh globs
# that directory for `main.qml` and headlessly smoke-tests every app it finds, and
# a Flutter binary swept into that loop breaks it. /usr/bin/moplayer (from
# system_files) is the launcher that runs this bundle from the right cwd.
COPY --from=moplayer-build /out/ /usr/lib/moplayer/

# Mira: /usr/lib/mira/app is her runtime tree, /usr/lib/mira/site the pinned packages only she
# imports (PYTHONPATH in /usr/bin/mira). Outside /usr/share/moos/apps for the same reason as
# MoPlayer: that directory is the QML smoke gate's, and Mira has her own gate in build.sh.
COPY --from=mira-build /out/app/ /usr/lib/mira/app/
COPY --from=mira-build /out/site/ /usr/lib/mira/site/
COPY --from=community-build /out/community/ /usr/lib/moos-community/community/

# The QML host that gives MoOS's apps their real app_id — the single stripped
# binary from the qmlshell-build stage. Must land BEFORE build.sh runs, which
# gates the SHIPPED binary (ldd + structural hardening).
COPY --from=qmlshell-build /out/moos-qml-shell /usr/bin/moos-qml-shell
COPY --from=kcm-contract /out/kcm/usr/ /usr/

# Run the build script:
#   - /ctx is the bind-mounted build_files stage (see above)
#   - /akmods is the bind-mounted NVIDIA RPM stage (empty for the generic edition)
#   - /var/cache and /var/log are cache mounts: their contents speed up
#     rebuilds but never persist into the final image (bootc lint requires
#     a clean /var). Lock the complete RUN: simultaneous image builds must
#     not remove cached RPMs while another transaction still needs them.
#   - /tmp is a tmpfs: scratch space that also never persists
# NOTE: invoked via `bash` (not ./build.sh) on purpose — this repo is edited
# on Windows, where git usually drops the executable bit.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=akmods,source=/,target=/akmods \
    --mount=type=bind,from=plymouth-build,source=/out,target=/plymouth-rpms \
    --mount=type=cache,sharing=locked,dst=/var/cache \
    --mount=type=cache,sharing=locked,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    MOOS_IMAGE_NAME="${IMAGE_NAME}" bash /ctx/build.sh
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    if [ "$IMAGE_NAME" != moos-cloud ]; then python3 /ctx/smocf05/admit.py verify-installed; fi

# Final gate: validate that the result is a well-formed bootc container
# (clean /var, valid ostree layout, kernel present, ...). The build FAILS
# here if the image is not deployable — cheap insurance before CI push.
RUN /usr/bin/mokernel --version | grep -q "^MoKernel rev [0-9][0-9]* on Linux "
RUN bootc container lint

# The base image carries registry-facing Artifact Hub links for its own project.
# They are not desktop files, but they are public image metadata, so overwrite
# them after every build step with MoOS-owned documentation and artwork.
LABEL org.opencontainers.image.documentation="https://github.com/moalfarras-sys/moos-image#readme" \
      io.artifacthub.package.readme-url="https://raw.githubusercontent.com/moalfarras-sys/moos-image/main/README.md" \
      io.artifacthub.package.logo-url="https://raw.githubusercontent.com/moalfarras-sys/moos-image/main/system_files/usr/share/pixmaps/moos-logo.png"
