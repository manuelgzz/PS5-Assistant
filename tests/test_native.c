#include "telemetry.h"
#include <assert.h>
int main(void) {
    ps5a_schedule s;
    ps5a_schedule_init(&s, 1000);
    assert(ps5a_due(&s, PS5A_SYSTEM, 1000));
    assert(!ps5a_due(&s, PS5A_THERMAL, 1000));
    assert(ps5a_due(&s, PS5A_THERMAL, 3000));
    assert(ps5a_due(&s, PS5A_HARDWARE, 5000));
    ps5a_complete(&s, PS5A_SYSTEM, 1000);
    assert(!ps5a_due(&s, PS5A_SYSTEM, 30999));
    assert(ps5a_due(&s, PS5A_SYSTEM, 31000));
    ps5a_complete(&s, PS5A_SYSTEM, 90000);
    assert(!ps5a_due(&s, PS5A_SYSTEM, 90000));
    assert(ps5a_due(&s, PS5A_SYSTEM, 120000));
    assert(!ps5a_due(&s, (ps5a_group)-1, 120000));
    return 0;
}
