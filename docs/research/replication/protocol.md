# Replication design

This supplementary study uses the project at b3c99acc30078c820f313e2988873a40546f224d. Freeze 32 new deterministic master seeds from design.py before scoring. Exclude the published run and prior exploratory replication. No early stopping or seed replacement.

Apply the original rule in each mode separately, including bias, slope, benchmark significance, tie order and fallback. Use all 11 qualifying runs and 4 size bands with 1,000 books each, 500 even for selection and 500 odd for reporting. Repeat tail calibration and tuning on separate streams for every seed and scenario. Exclude oracle and stress runs from decisions as in the original protocol.

Report selection frequencies with Wilson 95% intervals across seeds. Also distinguish lowest primary score before qualification and tie breaking from the method selected. On held-out books report the selected method, all fixed choices and the lowest-score method per seed. Estimate the cost of retaining status versus each alternative using paired log ratios of normalized mean squared error, averaging the 44 cells equally within each seed and then the seeds equally. Back-transform the mean and 95% paired t interval across seeds. Treat the hindsight minimum as an optimistic diagnostic. Do not count modes or halves as independent seeds.

Check a fixed severity choice at K_s = 300 (published S0 setting) separately from scenario-specific tuning. The published S0 regression minimum of 10 gives the same answer as status on a ten-year triangle. These are secondary checks and do not enter selection. This study does not modify the published protocol, paper or calculator.
