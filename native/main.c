#include "telemetry.h"
#include <stdio.h>

/* Portable, host-only dry run. No PS5 hardware access and no dummy readings
 * presented as real console data. Future authorized providers and transports
 * should use the scheduler without changing its timing rules. */
int main(void) {
    ps5a_schedule s;
    ps5a_schedule_init(&s, 0);
    for (uint64_t ms = 0; ms <= 65000; ms += 1000) {
        for (unsigned g = 0; g < PS5A_GROUPS; ++g) {
            if (!ps5a_due(&s, (ps5a_group)g, ms)) continue;
            printf("{\"mode\":\"host_dry_run\",\"group\":\"%s\",\"simulation_ms\":%llu,\"available\":false}\n",
                   ps5a_group_name((ps5a_group)g), (unsigned long long)ms);
            ps5a_complete(&s, (ps5a_group)g, ms);
        }
    }
    return 0;
}
