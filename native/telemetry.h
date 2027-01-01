#ifndef PS5A_TELEMETRY_H
#define PS5A_TELEMETRY_H
#include <stdbool.h>
#include <stdint.h>

typedef enum { PS5A_SYSTEM, PS5A_THERMAL, PS5A_HARDWARE, PS5A_GROUPS } ps5a_group;
typedef struct {
    uint64_t next_ms[PS5A_GROUPS];
    uint32_t interval_ms[PS5A_GROUPS];
} ps5a_schedule;

void ps5a_schedule_init(ps5a_schedule *s, uint64_t now_ms);
bool ps5a_due(const ps5a_schedule *s, ps5a_group group, uint64_t now_ms);
void ps5a_complete(ps5a_schedule *s, ps5a_group group, uint64_t now_ms);
const char *ps5a_group_name(ps5a_group group);
#endif
