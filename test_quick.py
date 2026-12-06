from pda import Reason, Simulator, load_pda_from_dict, run

# 1. Test DPDA: a^n b^n (n >= 0)
pda_anbn = load_pda_from_dict({
    "name": "a^n b^n",
    "states": ["q0", "q1", "q2", "q3"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q0", "q3"],
    "acceptance_mode": "final_state",
    "transitions": [
        {"from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["A", "Z"]},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": ["A", "A"]},
        {"from": "q1", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "",  "pop": "Z", "to": "q3", "push": ["Z"]},
    ],
})

print("=== 1. TEST DPDA a^n b^n ===")
for s in ["", "ab", "aabb", "aab", "123"]:
    res = run(pda_anbn, s)
    print(f"Input {s!r:8} -> accepted={str(res.accepted):5} | {res.reason} | {res.reason_detail}")

print("\n--- Trace chi tiết của 'aabb' ---")
res_aabb = run(pda_anbn, "aabb")
for st in res_aabb.path:
    trans = st.transition.format_label() if st.transition else "START"
    rem = st.remaining_input or "ε"
    print(f"Bước {st.step}: state={st.config.state} | rem={rem:4} | stack={st.config.format_stack():6} | {trans}")

# 2. Test NPDA: ww^R
pda_wwr = load_pda_from_dict({
    "name": "ww^R",
    "states": ["q0", "q1", "q2"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A", "B"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q2"],
    "transitions": [
        {"from": "q0", "input": "a", "pop": "", "to": "q0", "push": ["A"]},
        {"from": "q0", "input": "b", "pop": "", "to": "q0", "push": ["B"]},
        {"from": "q0", "input": "",  "pop": "", "to": "q1", "push": []},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": []},
        {"from": "q1", "input": "b", "pop": "B", "to": "q1", "push": []},
        {"from": "q1", "input": "",  "pop": "Z", "to": "q2", "push": ["Z"]},
    ],
})

print("\n=== 2. TEST NPDA ww^R ===")
for s in ["", "aa", "abba", "aba", "ab"]:
    res = run(pda_wwr, s)
    print(f"Input {s!r:8} -> accepted={str(res.accepted):5} | số node cây={len(res.tree):2} | {res.reason}")

# 3. Test vòng lặp ε + nhánh chấp nhận (chứng minh BFS không bị treo như DFS)
pda_loop = load_pda_from_dict({
    "name": "epsilon_loop_guard",
    "states": ["q0", "q1"],
    "input_alphabet": ["a"],
    "stack_alphabet": ["Z", "X"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q1"],
    "transitions": [
        {"from": "q0", "input": "",  "pop": "", "to": "q0", "push": ["X"]},
        {"from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["Z"]},
    ],
})
print("\n=== 3. TEST VÒNG LẶP ε ===")
print("Có nhánh hợp lệ ('a'):", run(pda_loop, "a", max_steps=50, max_stack=20).reason)
print("Chạm max_stack (''):  ", run(pda_loop, "", max_steps=100, max_stack=5).reason)
print("Chạm max_steps (''):  ", run(pda_loop, "", max_steps=5, max_stack=100).reason)

# 4. Test Step / Step Back (dùng cho Web UI TV5)
print("\n=== 4. TEST STEP / BACK ('ab') ===")
sim = Simulator(pda_anbn)
snap = sim.init_step("ab")
history = [snap]
while not snap.done:
    snap = sim.step(snap, "ab")
    history.append(snap)
print(f"Số bước Step: {len(history) - 1} | accepted={snap.accepted} | active_states cuối={snap.active_states()}")