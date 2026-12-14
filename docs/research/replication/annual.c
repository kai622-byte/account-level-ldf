// Last observed event per claim at each annual valuation, in claim order.
// Accumulate just the 10x10 book triangles and five most recent account years.
// Arrays are initialized in Python. Channels are incurred, reported and open.
#include <stdint.h>

int annual(int64_t n, int64_t accounts, const int64_t *claim, const int64_t *account,
           const int64_t *origin, const double *time, const double *incurred,
           const int8_t *closed, double *triangle, double *latest) {
    for (int64_t start = 0, stop; start < n; start = stop) {
        int64_t a = account[start], y = origin[start];
        if (a < 0 || a >= accounts || y < 0 || y >= 10) return 1;
        if (start && claim[start] <= claim[start-1]) return 2;
        stop = start + 1;
        while (stop < n && claim[stop] == claim[start]) {
            if (time[stop] < time[stop-1]) return 3;
            ++stop;
        }
        int64_t next = start;
        for (int age = 1; age <= 10-y; ++age) {
            while (next < stop && time[next] <= y + age) ++next;
            if (next == start) continue;
            double *cell = triangle + 3 * (10*y + age-1);
            cell[0] += incurred[next-1];
            cell[1] += 1;
            cell[2] += !closed[next-1];
            if (age + y == 10 && y >= 5) {
                double *row = latest + 3 * (5*a + y-5);
                row[0] += incurred[next-1];
                row[1] += 1;
                row[2] += !closed[next-1];
            }
        }
    }
    return 0;
}
