// Dữ liệu giả cho UI khi engine (TV1) chưa chạy được. Định dạng: docs/data-contract.md
// Dùng khi mở index.html trực tiếp; chạy qua server thì UI gọi engine thật.
(function () {
  const N = (id, parent, via, state, remaining, stack, status = "open") =>
    ({ id, parent, via, state, remaining, stack: stack.split(""), status });

  function chainResult(accepted, reason, nodes) {
    const path = nodes.map((n, i) => ({ step: i, node: n.id, state: n.state,
      remaining: n.remaining, stack: n.stack, via: n.via }));
    return { accepted, reason, path, tree: { nodes } };
  }

  const anbn_aabb = chainResult(true, "Đọc hết input và dừng ở q2 (trạng thái kết thúc)", [
    N("n0", null, null, "q0", "aabb", "Z"),
    N("n1", "n0", 0, "q0", "abb", "AZ"),
    N("n2", "n1", 1, "q0", "bb", "AAZ"),
    N("n3", "n2", 2, "q1", "b", "AZ"),
    N("n4", "n3", 3, "q1", "", "Z"),
    N("n5", "n4", 4, "q2", "", "Z", "accept"),
  ]);

  const anbn_aab = chainResult(false,
    "Hết input ở q1 (không phải trạng thái kết thúc), stack còn AZ: thiếu 1 ký tự b", [
    N("n0", null, null, "q0", "aab", "Z"),
    N("n1", "n0", 0, "q0", "ab", "AZ"),
    N("n2", "n1", 1, "q0", "b", "AAZ"),
    N("n3", "n2", 2, "q1", "", "AZ", "dead"),
  ]);

  // wwR / "abba": cây BFS đầy đủ, nhánh chấp nhận n0-n1-n4-n7-n8-n9-n10
  const wNodes = [
    N("n0", null, null, "q0", "abba", "Z"),
    N("n1", "n0", 0, "q0", "bba", "aZ"),
    N("n2", "n0", 6, "q1", "abba", "Z"),
    N("n3", "n2", 11, "q2", "abba", "Z", "dead"),
    N("n4", "n1", 4, "q0", "ba", "baZ"),
    N("n5", "n1", 7, "q1", "bba", "aZ", "dead"),
    N("n6", "n4", 5, "q0", "a", "bbaZ"),
    N("n7", "n4", 8, "q1", "ba", "baZ"),
    N("n8", "n7", 10, "q1", "a", "aZ"),
    N("n9", "n8", 9, "q1", "", "Z"),
    N("n10", "n9", 11, "q2", "", "Z", "accept"),
    N("n11", "n6", 2, "q0", "", "abbaZ"),
    N("n12", "n6", 8, "q1", "a", "bbaZ", "dead"),
    N("n13", "n11", 7, "q1", "", "abbaZ", "dead"),
  ];
  const byId = Object.fromEntries(wNodes.map(n => [n.id, n]));
  const wPath = ["n0", "n1", "n4", "n7", "n8", "n9", "n10"].map((id, i) => {
    const n = byId[id];
    return { step: i, node: id, state: n.state, remaining: n.remaining, stack: n.stack, via: n.via };
  });
  const wwr_abba = { accepted: true,
    reason: "Có nhánh đoán đúng điểm giữa (sau 'ab') đọc hết input và tới q2",
    path: wPath, tree: { nodes: wNodes } };

  window.MOCK = {
    runs: { "anbn|aabb": anbn_aabb, "anbn|aab": anbn_aab, "wwr|abba": wwr_abba },
  };
})();

// PDA mẫu dự phòng khi chưa có examples/ của TV3 (định dạng giống pda/loader.py: push là list)
window.MOCK.examples = {
 "anbn": {
  "name": "a^n b^n (n >= 1)",
  "states": [
   "q0",
   "q1",
   "q2"
  ],
  "input_alphabet": [
   "a",
   "b"
  ],
  "stack_alphabet": [
   "A",
   "Z"
  ],
  "start_state": "q0",
  "start_stack": "Z",
  "accept_states": [
   "q2"
  ],
  "accept_mode": "final_state",
  "transitions": [
   {
    "from": "q0",
    "input": "a",
    "pop": "Z",
    "to": "q0",
    "push": [
     "A",
     "Z"
    ]
   },
   {
    "from": "q0",
    "input": "a",
    "pop": "A",
    "to": "q0",
    "push": [
     "A",
     "A"
    ]
   },
   {
    "from": "q0",
    "input": "b",
    "pop": "A",
    "to": "q1",
    "push": []
   },
   {
    "from": "q1",
    "input": "b",
    "pop": "A",
    "to": "q1",
    "push": []
   },
   {
    "from": "q1",
    "input": "",
    "pop": "Z",
    "to": "q2",
    "push": [
     "Z"
    ]
   }
  ]
 },
 "wwr": {
  "name": "w w^R (NPDA)",
  "states": [
   "q0",
   "q1",
   "q2"
  ],
  "input_alphabet": [
   "a",
   "b"
  ],
  "stack_alphabet": [
   "a",
   "b",
   "Z"
  ],
  "start_state": "q0",
  "start_stack": "Z",
  "accept_states": [
   "q2"
  ],
  "accept_mode": "final_state",
  "transitions": [
   {
    "from": "q0",
    "input": "a",
    "pop": "Z",
    "to": "q0",
    "push": [
     "a",
     "Z"
    ]
   },
   {
    "from": "q0",
    "input": "a",
    "pop": "a",
    "to": "q0",
    "push": [
     "a",
     "a"
    ]
   },
   {
    "from": "q0",
    "input": "a",
    "pop": "b",
    "to": "q0",
    "push": [
     "a",
     "b"
    ]
   },
   {
    "from": "q0",
    "input": "b",
    "pop": "Z",
    "to": "q0",
    "push": [
     "b",
     "Z"
    ]
   },
   {
    "from": "q0",
    "input": "b",
    "pop": "a",
    "to": "q0",
    "push": [
     "b",
     "a"
    ]
   },
   {
    "from": "q0",
    "input": "b",
    "pop": "b",
    "to": "q0",
    "push": [
     "b",
     "b"
    ]
   },
   {
    "from": "q0",
    "input": "",
    "pop": "Z",
    "to": "q1",
    "push": [
     "Z"
    ]
   },
   {
    "from": "q0",
    "input": "",
    "pop": "a",
    "to": "q1",
    "push": [
     "a"
    ]
   },
   {
    "from": "q0",
    "input": "",
    "pop": "b",
    "to": "q1",
    "push": [
     "b"
    ]
   },
   {
    "from": "q1",
    "input": "a",
    "pop": "a",
    "to": "q1",
    "push": []
   },
   {
    "from": "q1",
    "input": "b",
    "pop": "b",
    "to": "q1",
    "push": []
   },
   {
    "from": "q1",
    "input": "",
    "pop": "Z",
    "to": "q2",
    "push": [
     "Z"
    ]
   }
  ]
 }
};
