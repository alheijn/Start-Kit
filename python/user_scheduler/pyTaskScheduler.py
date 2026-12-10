"""
pyTaskScheduler.py - Python Task Scheduler (Assignment 1, Exercise 1, slide 68).

Main ideas from the lecture slides:
1. Precompute exact BFS distances on the 4-connected grid for smaller maps,
   and fall back to Manhattan distance on large maps (might otherwise exceed preprocessTimeLimit).
2. Assign tasks with the Hungarian method (scipy linear_sum_assignment),
   minimizing travel to the first errand plus through all errands (slides 37...).
3. Cache newly revealed task info incrementally so plan() stays fast and
   leaves most of the time budget to the planner (slides 21, 24).
4. Fall back to O(m*n) greedy assignment for very large teams
"""
import time
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
import MAPF

MAX_BFS_CELLS = 5000         # skip all-pairs BFS on maps larger than ~70x70 (slide 24)
MAX_HUNGARIAN_AGENTS = 600   # switch from O(n^3) Hungarian to O(m*n) greedy above this (slides 27, 63)
UNREACHABLE_DIST = 1_000_000


class pyTaskScheduler:
    def __init__(self):
        self.env = None
        self.dist_matrix = None       # precomputed N x N BFS distance table (or None for Manhattan)
        self.unassigned_tasks = set() # open tasks not yet assigned to a robot
        self.task_first_loc = {}      # task_id -> first errand location
        self.task_internal_cost = {}  # task_id -> distance through all errands of the task

    def initialize(self, preprocess_time_limit: int):
        """
        Precompute exact shortest-path distances on the 4-connected grid (slide 62) for small/medium maps (e.g. 32x32 or 64x64).
        For larger maps, fall back to Manhattan distance at runtime - e.g. for a 256x256 map
        (65,536 cells), all-pairs BFS would likely exceed preprocessTimeLimit (slide 24, driver.cpp).
        """
        rows = self.env.rows
        cols = self.env.cols
        num_cells = rows * cols

        if num_cells > MAX_BFS_CELLS:
            self.dist_matrix = None
            return

        # 1. Build 4-connected graph of free cells (0 = free, 1 = obstacle; slide 18)
        grid = np.asarray(self.env.map, dtype=np.int8)
        grid_2d = grid.reshape(rows, cols)

        # horizontal neighbors
        horiz = (grid_2d[:, :-1] == 0) & (grid_2d[:, 1:] == 0)
        hr, hc = np.nonzero(horiz)
        h_src = hr * cols + hc
        h_dst = h_src + 1

        # vertical neighbors
        vert = (grid_2d[:-1, :] == 0) & (grid_2d[1:, :] == 0)
        vr, vc = np.nonzero(vert)
        v_src = vr * cols + vc
        v_dst = v_src + cols

        src_nodes = np.concatenate([h_src, v_src])
        dst_nodes = np.concatenate([h_dst, v_dst])
        weights = np.ones(len(src_nodes), dtype=np.int8)

        # 2. Run all-pairs unweighted BFS in C via SciPy (slide 62)
        graph = csr_matrix((weights, (src_nodes, dst_nodes)), shape=(num_cells, num_cells))
        dists = shortest_path(graph, directed=False, unweighted=True)
        dists = np.where(np.isinf(dists), UNREACHABLE_DIST, dists)
        self.dist_matrix = dists.astype(np.int32)

    def _greedy_assign(self, free_agents: list, tasks: list, agent_locs: list,
                       task_first_locs: list, task_internal_costs: list,
                       schedule: list, deadline: float):
        """
        Simple O(m * n) greedy fallback: each free robot picks the lowest-cost
        free task, stopping early if the time budget runs out (slides 62-63).
        """
        cols = self.env.cols
        remaining = list(range(len(tasks)))
        task_r = [loc // cols for loc in task_first_locs]
        task_c = [loc % cols for loc in task_first_locs]

        for idx, agent_id in enumerate(free_agents):
            if not remaining or time.perf_counter() >= deadline:
                break
            aloc = agent_locs[idx]
            ar, ac = divmod(aloc, cols)
            best_pos = -1
            best_cost = UNREACHABLE_DIST * 10

            for pos, t_idx in enumerate(remaining):
                if self.dist_matrix is not None:
                    d = int(self.dist_matrix[aloc, task_first_locs[t_idx]])
                else:
                    d = abs(ar - task_r[t_idx]) + abs(ac - task_c[t_idx])
                c = d + task_internal_costs[t_idx]
                if c < best_cost:
                    best_cost = c
                    best_pos = pos

            if best_pos != -1:
                chosen_t_idx = remaining.pop(best_pos)
                chosen_tid = tasks[chosen_t_idx]
                schedule[agent_id] = chosen_tid
                self.unassigned_tasks.discard(chosen_tid)

    def plan(self, time_limit: int) -> list:
        """
        Assign open tasks to free robots using the Hungarian method, or greedy
        for very large batches (slides 62-63).
        """
        # Use at most 40% of time_limit so the anytime planner keeps most of the budget (see slide 24)
        deadline = time.perf_counter() + (time_limit * 0.4) / 1000.0
        env = self.env
        cols = env.cols

        # 1. Cache first errand and internal errand-chain length for newly revealed tasks (slides 21, 62)
        task_pool = env.task_pool
        for t_id in env.new_tasks:
            self.unassigned_tasks.add(t_id)
            if t_id not in self.task_first_loc:
                locs = task_pool[t_id].locations
                self.task_first_loc[t_id] = locs[0]
                internal = 0
                for k in range(len(locs) - 1):
                    u, v = locs[k], locs[k + 1]
                    if self.dist_matrix is not None:
                        internal += int(self.dist_matrix[u, v])
                    else:
                        # Manhattan distance fallback (slide 62)
                        r1, c1 = divmod(u, cols)
                        r2, c2 = divmod(v, cols)
                        internal += abs(r1 - r2) + abs(c1 - c2)
                self.task_internal_cost[t_id] = internal

        # 2. Find all currently free robots (schedule[i] == -1; slide 21)
        schedule = list(env.curr_task_schedule)
        free_agents = [i for i, t in enumerate(schedule) if t == -1]
        if not free_agents or not self.unassigned_tasks:
            return schedule

        tasks = list(self.unassigned_tasks)
        agent_locs = [env.curr_states[a].location for a in free_agents]
        task_first_locs = [self.task_first_loc[t] for t in tasks]
        task_internal_costs = [self.task_internal_cost[t] for t in tasks]

        # 3. Solve assignment: Hungarian method if small enough, otherwise greedy
        if len(free_agents) <= MAX_HUNGARIAN_AGENTS and len(tasks) <= 2000:
            # Cost C[i, j] = dist(robot_i, first_errand_j) + internal_cost(task_j) (slide 62)
            a_locs = np.asarray(agent_locs, dtype=np.int32)
            t_locs = np.asarray(task_first_locs, dtype=np.int32)
            t_costs = np.asarray(task_internal_costs, dtype=np.int32)

            if self.dist_matrix is not None:
                dist_to_first = self.dist_matrix[np.ix_(a_locs, t_locs)]
            else:
                ar, ac = (a_locs // cols)[:, None], (a_locs % cols)[:, None]
                tr, tc = (t_locs // cols)[None, :], (t_locs % cols)[None, :]
                dist_to_first = np.abs(ar - tr) + np.abs(ac - tc)

            cost_matrix = dist_to_first + t_costs[None, :]

            # Optimal assignment via SciPy's Hungarian solver (as noted in slide 63)
            row_ind, col_ind = linear_sum_assignment(cost_matrix)
            for r, c in zip(row_ind, col_ind):
                chosen_tid = tasks[c]
                schedule[free_agents[r]] = chosen_tid
                self.unassigned_tasks.discard(chosen_tid)
        else:
            self._greedy_assign(
                free_agents,
                tasks,
                agent_locs,
                task_first_locs,
                task_internal_costs,
                schedule,
                deadline,
            )

        return schedule
