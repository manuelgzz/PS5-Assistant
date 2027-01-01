#include "telemetry.h"

void ps5a_schedule_init(ps5a_schedule *s, uint64_t now_ms) {
    const uint32_t intervals[PS5A_GROUPS] = {30000, 30000, 60000};
    for (unsigned i = 0; i < PS5A_GROUPS; i++) {
        s->interval_ms[i] = intervals[i];
        s->next_ms[i] = now_ms + 2000u * i;
    }
}

bool ps5a_due(const ps5a_schedule *s, ps5a_group group, uint64_t now_ms) {
    return (unsigned)group < PS5A_GROUPS && now_ms >= s->next_ms[group];
}

void ps5a_complete(ps5a_schedule *s, ps5a_group group, uint64_t now_ms) {
    if ((unsigned)group < PS5A_GROUPS) s->next_ms[group] = now_ms + s->interval_ms[group];
}

const char *ps5a_group_name(ps5a_group group) {
    static const char *names[] = {"system", "thermal", "hardware"};
    return (unsigned)group < PS5A_GROUPS ? names[group] : "invalid";
}
