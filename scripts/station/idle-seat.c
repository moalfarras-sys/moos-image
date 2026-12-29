/* Observe seat inactivity without acquiring input or inhibiting idle.
 * Requires the ext-idle-notify-v1 version 2 client header and private code.
 * The caller must bound the wait and discard samples on exit or resume.
 */
#include <stdio.h>
#include <string.h>
#include <wayland-client.h>
#include "idle.h"

static struct wl_seat *seat;
static struct ext_idle_notifier_v1 *notifier;
static uint32_t seat_id, notifier_id;
static int unavailable;

static void global(void *data, struct wl_registry *registry, uint32_t id,
                   const char *name, uint32_t version)
{
    if (!strcmp(name, "wl_seat")) {
        if (seat) {
            unavailable = 1;
            return;
        }
        seat_id = id;
        seat = wl_registry_bind(registry, id, &wl_seat_interface, 1);
    }
    if (!strcmp(name, "ext_idle_notifier_v1") && version >= 2) {
        notifier_id = id;
        notifier = wl_registry_bind(registry, id, &ext_idle_notifier_v1_interface, 2);
    }
}

static void removed(void *data, struct wl_registry *registry, uint32_t id)
{
    if (id == seat_id || id == notifier_id)
        unavailable = 1;
}

static void idled(void *data, struct ext_idle_notification_v1 *notification)
{
    puts("idle");
    fflush(stdout);
}

static void resumed(void *data, struct ext_idle_notification_v1 *notification)
{
    unavailable = 1;
}

int main(void)
{
    struct wl_display *display = wl_display_connect(NULL);
    if (!display)
        return 1;
    struct wl_registry *registry = wl_display_get_registry(display);
    const struct wl_registry_listener globals = {global, removed};
    if (!registry || wl_registry_add_listener(registry, &globals, NULL) < 0 ||
        wl_display_roundtrip(display) < 0 || unavailable || !seat || !notifier)
        return 2;

    const struct ext_idle_notification_v1_listener listener = {idled, resumed};
    struct ext_idle_notification_v1 *notification =
        ext_idle_notifier_v1_get_input_idle_notification(notifier, 5000, seat);
    if (!notification || ext_idle_notification_v1_add_listener(notification, &listener, NULL) < 0)
        return 2;
    while (!unavailable && wl_display_dispatch(display) >= 0) {}
    return 3;
}
