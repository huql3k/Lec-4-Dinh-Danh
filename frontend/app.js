/* ==========================================================================
   Lab 04: Định danh (Naming) — Lecture-Faithful Visual Simulation Controller
   Matches Phenikaa University "ĐỊNH DANH" lecture slides (pages 11–29):
     1. Broadcast / Multicast (Slide 12–14: Router Star + B1/B2/B3 ARP flow)
     2. Forwarding Pointers   (Slide 15–18: Stub Chain + Shortcut return)
     3. Home-based            (Slide 19–20: Home Agent Triangle Steps 1–4)
     4. DHT – Chord           (Slide 21–24: True Clockwise 0..31 Ring + K boxes)
     5. Hierarchical          (Slide 28–29: Nested Domains + Up/Down Tree)
   ========================================================================== */

(() => {
  const state = {
    data: null,
    selectedCarId: "CAR-01",
    activeSim: "broadcast", // "broadcast" | "forwarding" | "home" | "chord" | "hierarchical"
    bmMode: "broadcast", // "broadcast" | "multicast" (sub-mode for Tab 1)
    activeLookup: null,
    activeScenario: "current", // "current" | "multi" | "scaling"
    animTimer: null,
    animStepIdx: -1,
  };

  const PRINCIPLES = {
    broadcast: {
      title: "1. Quảng bá / Truyền thông nhóm (Slide 12–14 · Kiểu ARP)",
      desc: "B1: Gửi định danh qua Router tới toàn mạng (Broadcast) hoặc nhóm nút (Multicast) → B2: Nút khớp trả về địa chỉ → B3: Nhận ánh xạ.",
    },
    forwarding: {
      title: "2. Con trỏ chuyển tiếp — Forwarding Pointer (Slide 15–18)",
      desc: "Xe rời nút cũ để lại cặp [Server stub → Client stub] trỏ tới nút mới; truy vấn dò lưu vết theo chuỗi và trả địa chỉ về (có thể tạo shortcut).",
    },
    home: {
      title: "3. Giải pháp Home-based — Dựa vào Home Agent (Slide 19–20)",
      desc: "1. Hỏi Nút gốc (Home) → 2. Home trả địa chỉ tạm trú (care-of) → 3. Kết nối tới vị trí hiện tại → 4. Các gói tin sau gửi trực tiếp.",
    },
    chord: {
      title: "4. Bảng băm phân tán DHT – Chord (Slide 21–24 · Vòng m = 5, 0..31)",
      desc: "Khóa k = SHA-1(ID) mod 32 đặt tại nút successor(k) đầu tiên ≥ k theo chiều kim đồng hồ. Tìm đơn giản: chuyển tiếp dần theo successor(n).",
    },
    hierarchical: {
      title: "5. Giải pháp Phân cấp — Hierarchical Domains (Slide 28–29)",
      desc: "Cây domain lồng nhau: không có bản ghi thì đi lên nút cha (nét đứt) tới nút M biết về xe, rồi đi xuống con (nét liền) tới domain lá.",
    },
  };

  const COMPLEXITY_MAP = {
    Broadcast: "O(N)",
    "Forwarding Pointers": "O(k)",
    "Home-based": "O(1)",
    "DHT - Chord (Successor)": "O(N) / O(log N)",
    Hierarchical: "O(h)",
  };

  const $ = (id) => document.getElementById(id);

  // --------------------------------------------------------------------------
  // Utilities
  // --------------------------------------------------------------------------

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const payload = await res.json();
    if (!res.ok) throw new Error(payload.error || "Yêu cầu thất bại.");
    return payload;
  }

  function showToast(message, isError = false) {
    const region = $("toast-region");
    const div = document.createElement("div");
    div.className = `toast${isError ? " toast-error" : ""}`;
    div.textContent = message;
    region.appendChild(div);
    setTimeout(() => {
      div.style.opacity = "0";
      setTimeout(() => div.remove(), 200);
    }, 3200);
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function shortLabel(methodName) {
    if (methodName.startsWith("Multicast")) return "Multicast";
    if (methodName.startsWith("Forwarding")) return "Forwarding";
    if (methodName.startsWith("DHT")) return "DHT-Chord";
    return methodName;
  }

  function getComplexity(methodName) {
    if (methodName.startsWith("Multicast")) return "O(|G|)";
    return COMPLEXITY_MAP[methodName] || "—";
  }

  function reducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function parseNodeNum(tok) {
    const m = String(tok).match(/(\d+)/);
    return m ? Number(m[1]) : null;
  }

  function methodKeyFromResultName(name) {
    if (name === "Broadcast") return { sim: "broadcast", bm: "broadcast" };
    if (name.startsWith("Multicast")) return { sim: "broadcast", bm: "multicast" };
    if (name.startsWith("Forwarding")) return { sim: "forwarding", bm: null };
    if (name === "Home-based") return { sim: "home", bm: null };
    if (name.startsWith("DHT")) return { sim: "chord", bm: null };
    return { sim: "hierarchical", bm: null };
  }

  function activeApiMethod() {
    if (state.activeSim === "broadcast") return state.bmMode;
    return state.activeSim;
  }

  // --------------------------------------------------------------------------
  // State & Render Orchestration
  // --------------------------------------------------------------------------

  async function init() {
    const data = await api("/api/state");
    state.data = data;
    if (!data.cars[state.selectedCarId]) {
      state.selectedCarId = Object.keys(data.cars)[0] || "";
    }
    renderAll();
    // Run initial lookup for the default tab so the diagram is alive immediately!
    await runLookupForActiveSim(false);
  }

  function applyState(newData) {
    state.data = newData;
    if (!newData.cars[state.selectedCarId]) {
      state.selectedCarId = Object.keys(newData.cars)[0] || "";
    }
    renderAll();
  }

  function renderAll() {
    if (!state.data) return;
    renderStatus();
    renderMethodTabs();
    renderFleetControls();
    renderLectureSvg();
    renderTraceBox();
    renderComparisonSection();
  }

  function renderStatus() {
    const d = state.data;
    $("live-status-text").textContent =
      `${d.sorted_node_ids.length} nút · ${Object.keys(d.cars).length} ô tô · ${d.total_migrations} lần di chuyển`;
  }

  function renderMethodTabs() {
    document.querySelectorAll(".mtab").forEach((btn) => {
      const act = btn.dataset.sim === state.activeSim;
      btn.classList.toggle("active", act);
      btn.setAttribute("aria-selected", String(act));
    });
    const info = PRINCIPLES[state.activeSim];
    $("principle-title").textContent = info.title;
    $("principle-desc").textContent = info.desc;

    const bmEl = $("bm-toggle");
    bmEl.classList.toggle("hidden", state.activeSim !== "broadcast");
    bmEl.querySelectorAll(".mini-btn").forEach((b) => {
      const act = b.dataset.bm === state.bmMode;
      b.classList.toggle("active", act);
      b.setAttribute("aria-pressed", String(act));
    });
  }

  function renderFleetControls() {
    const d = state.data;
    const carIds = Object.keys(d.cars);
    const list = $("car-list");
    list.innerHTML = "";

    carIds.forEach((cid) => {
      const c = d.cars[cid];
      const isSel = cid === state.selectedCarId;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `car-item${isSel ? " selected" : ""}`;
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(isSel));
      btn.innerHTML = `
        <div class="car-left">
          <div class="car-title-line">
            <span class="car-id-tag">${esc(cid)}</span>
            <span>${esc(c.model)}</span>
          </div>
          <div class="car-sub-line">${esc(c.access_address)} · K${c.chord_key}→N${c.chord_responsible_node}</div>
        </div>
        <span class="car-node-pill">Nút ${c.current_node_id}</span>
      `;
      btn.addEventListener("click", () => {
        state.selectedCarId = cid;
        renderAll();
        runLookupForActiveSim(false);
      });
      list.appendChild(btn);
    });

    const sel = d.cars[state.selectedCarId];
    const moveCard = $("move-card");
    if (!sel) {
      moveCard.classList.add("hidden");
      return;
    }
    moveCard.classList.remove("hidden");
    $("move-car-label").textContent = state.selectedCarId;
    $("move-car-addr").textContent = sel.access_address;
    $("move-car-route").textContent =
      `Home: Nút ${sel.home_node_id} · Lộ trình: ${sel.movement_history.join(" → ")} · Chord: K${sel.chord_key}→N${sel.chord_responsible_node}`;

    const grid = $("move-node-buttons");
    grid.innerHTML = "";
    d.sorted_node_ids.forEach((nid) => {
      const node = d.nodes[String(nid)];
      const isCurr = sel.current_node_id === nid;
      const b = document.createElement("button");
      b.type = "button";
      b.className = `node-move-btn${isCurr ? " is-current" : ""}`;
      b.disabled = isCurr;
      b.setAttribute("aria-pressed", String(isCurr));
      b.innerHTML = `<span>Nút ${nid}</span><span class="zone-mini">${isCurr ? "Đang ở đây" : node.zone}</span>`;
      b.addEventListener("click", () => handleMoveCar(state.selectedCarId, nid));
      grid.appendChild(b);
    });
  }

  // --------------------------------------------------------------------------
  // Hop Animation Control
  // --------------------------------------------------------------------------

  function stopAnim() {
    if (state.animTimer) {
      clearInterval(state.animTimer);
      state.animTimer = null;
    }
    state.animStepIdx = -1;
  }

  function playLookupAnimation(result) {
    stopAnim();
    state.activeLookup = result;
    const seq = result?.contacted_sequence || [];
    if (reducedMotion() || seq.length <= 1) {
      state.animStepIdx = seq.length - 1;
      renderLectureSvg();
      renderTraceBox();
      return;
    }
    state.animStepIdx = 0;
    renderLectureSvg();
    renderTraceBox();
    state.animTimer = setInterval(() => {
      state.animStepIdx += 1;
      renderLectureSvg();
      if (state.animStepIdx >= seq.length - 1) {
        clearInterval(state.animTimer);
        state.animTimer = null;
      }
    }, 240);
  }

  function currentProgress() {
    const seq = state.activeLookup?.contacted_sequence || [];
    if (!seq.length) return { seq: [], idx: -1, done: true };
    const idx = state.animStepIdx < 0 ? seq.length - 1 : Math.min(state.animStepIdx, seq.length - 1);
    return { seq, idx, done: idx >= seq.length - 1 };
  }

  // --------------------------------------------------------------------------
  // 5 LECTURE-FAITHFUL SVG DIAGRAMS
  // --------------------------------------------------------------------------

  function renderLectureSvg() {
    const svg = $("lecture-svg");
    if (!state.data) return;

    if (state.activeSim === "broadcast") svg.innerHTML = buildBroadcastStarSvg();
    else if (state.activeSim === "forwarding") svg.innerHTML = buildForwardingStubSvg();
    else if (state.activeSim === "home") svg.innerHTML = buildHomeBasedSvg();
    else if (state.activeSim === "chord") svg.innerHTML = buildChordRingSvg();
    else svg.innerHTML = buildHierarchicalDomainSvg();
  }

  // --- 1. BROADCAST / MULTICAST (Slide 12–14: Router Star Topology like ARP) ---
  function buildBroadcastStarSvg() {
    const d = state.data;
    const car = d.cars[state.selectedCarId];
    const r = state.activeLookup;
    const startNode = Number($("lookup-start-node").value);
    const { seq, idx, done } = currentProgress();
    const contactedNums = seq.slice(0, idx + 1).map(parseNodeNum).filter((n) => n !== null);
    const isMulticast = state.bmMode === "multicast";
    const targetGroup = ($("lookup-multicast-group").value || (car ? car.multicast_group : "GROUP_NORTH"));
    const groupMembers = isMulticast ? (d.multicast_groups[targetGroup] || [3, 9]) : d.sorted_node_ids;

    const rx = 390, ry = 195; // Central Router
    const pos = {
      3: { x: 135, y: 195, side: "left" },
      9: { x: 390, y: 58, side: "top" },
      17: { x: 390, y: 332, side: "bottom" },
      25: { x: 645, y: 195, side: "right" },
    };

    let out = `
      <defs>
        <marker id="bm-req" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-amber)" />
        </marker>
        <marker id="bm-rep" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-green)" />
        </marker>
      </defs>
    `;

    // Multicast group enclosure box when in Multicast mode
    if (isMulticast) {
      if (targetGroup === "GROUP_NORTH") {
        out += `<path d="M 48 228 L 48 160 L 310 14 L 470 14 L 470 106 L 230 245 Z" fill="rgba(56,189,248,0.07)" stroke="var(--viz-sky)" stroke-width="1.6" stroke-dasharray="6 4" />`;
        out += `<text x="90" y="42" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="11.5" font-weight="700">Nhóm ${targetGroup} {3, 9}</text>`;
      } else {
        out += `<path d="M 310 286 L 560 142 L 734 142 L 734 248 L 470 374 L 310 374 Z" fill="rgba(34,197,94,0.07)" stroke="var(--viz-green)" stroke-width="1.6" stroke-dasharray="6 4" />`;
        out += `<text x="580" y="362" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="11.5" font-weight="700">Nhóm ${targetGroup} {17, 25}</text>`;
      }
    }

    // Star links from Router to all 4 nodes
    d.sorted_node_ids.forEach((nid) => {
      const p = pos[nid];
      const inScope = groupMembers.includes(nid);
      const isHit = contactedNums.includes(nid);
      out += `<line x1="${rx}" y1="${ry}" x2="${p.x}" y2="${p.y}" stroke="${isHit ? "var(--viz-amber)" : "var(--viz-edge)"}" stroke-width="${isHit ? 2.6 : 1.5}" stroke-opacity="${inScope ? 0.9 : 0.3}" stroke-dasharray="${inScope ? "0" : "4 4"}" />`;
    });

    // B1 Request arrow (Client -> Router) & B2 Reply arrow (Found Node -> Router)
    const pStart = pos[startNode];
    if (pStart) {
      const x1 = pStart.x + (rx - pStart.x) * 0.30;
      const y1 = pStart.y + (ry - pStart.y) * 0.30 - 12;
      const x2 = pStart.x + (rx - pStart.x) * 0.72;
      const y2 = pStart.y + (ry - pStart.y) * 0.72 - 12;
      out += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--viz-amber)" stroke-width="2.4" marker-end="url(#bm-req)" />`;
      out += `
        <rect x="20" y="14" width="212" height="24" rx="5" fill="var(--color-card)" stroke="var(--viz-amber)" stroke-width="1.2" />
        <text x="126" y="30" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-heading)" font-size="10.2" font-weight="700">B1: Nút ${startNode} hỏi ${esc(state.selectedCarId)}?</text>
      `;
    }

    if (done && r && r.found && r.found_at_node && pos[r.found_at_node]) {
      const pf = pos[r.found_at_node];
      const x1 = pf.x + (rx - pf.x) * 0.30;
      const y1 = pf.y + (ry - pf.y) * 0.30 + 14;
      const x2 = pf.x + (rx - pf.x) * 0.72;
      const y2 = pf.y + (ry - pf.y) * 0.72 + 14;
      out += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--viz-green)" stroke-width="2.6" marker-end="url(#bm-rep)" />`;
      out += `
        <rect x="528" y="14" width="232" height="24" rx="5" fill="var(--color-card)" stroke="var(--viz-green)" stroke-width="1.2" />
        <text x="644" y="30" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10.2" font-weight="700">B2: Nút ${r.found_at_node} trả ${esc(r.access_address)}</text>
      `;
    }

    // Central Router Icon (Slide 14 style)
    out += `
      <circle cx="${rx}" cy="${ry}" r="28" fill="var(--color-card)" stroke="var(--viz-purple)" stroke-width="2.4" />
      <path d="M ${rx - 11} ${ry} L ${rx + 11} ${ry} M ${rx} ${ry - 11} L ${rx} ${ry + 11}" stroke="var(--viz-purple)" stroke-width="2" />
      <text x="${rx}" y="${ry + 44}" text-anchor="middle" fill="var(--viz-purple)" font-family="var(--font-heading)" font-size="11" font-weight="700">ROUTER</text>
    `;

    // Draw the 4 Host Nodes
    d.sorted_node_ids.forEach((nid) => {
      const p = pos[nid];
      const node = d.nodes[String(nid)];
      const hasCar = car && car.current_node_id === nid;
      const isClient = nid === startNode;
      const inScope = groupMembers.includes(nid);
      const isContacted = contactedNums.includes(nid);

      let stroke = inScope ? "var(--viz-edge)" : "var(--color-border)";
      if (isContacted) stroke = "var(--viz-amber)";
      if (hasCar) stroke = "var(--viz-green)";

      const w = 136, h = 58;
      out += `
        <rect x="${p.x - w / 2}" y="${p.y - h / 2}" width="${w}" height="${h}" rx="8" fill="var(--viz-node-bg)" stroke="${stroke}" stroke-width="${hasCar || isContacted ? 2.6 : 1.5}" opacity="${inScope || isClient ? 1 : 0.45}" />
        <text x="${p.x}" y="${p.y - 7}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="12.5" font-weight="700">Nút ${nid}${isClient ? " (Hỏi)" : ""}</text>
        <text x="${p.x}" y="${p.y + 10}" text-anchor="middle" fill="${hasCar ? "var(--viz-green)" : "var(--color-muted-foreground)"}" font-family="var(--font-heading)" font-size="10">${hasCar ? esc(state.selectedCarId + " · " + car.access_address.split(":")[0]) : (Object.keys(node.local_cars).length ? Object.keys(node.local_cars).join(", ") : "Không khớp")}</text>
      `;
    });

    return out;
  }

  // --- 2. FORWARDING POINTERS (Slide 15–18: Stub Chain + Return Shortcut) ---
  function buildForwardingStubSvg() {
    const d = state.data;
    const car = d.cars[state.selectedCarId];
    const { seq, idx, done } = currentProgress();
    const r = state.activeLookup;

    // Build actual live pointer chain from car's home/start node
    const chain = [];
    if (car) {
      const seen = new Set();
      let curr = car.home_node_id;
      while (curr !== undefined && !seen.has(curr)) {
        seen.add(curr);
        chain.push(curr);
        const node = d.nodes[String(curr)];
        if (state.selectedCarId in node.local_cars) break;
        curr = node.forwarding_pointers[state.selectedCarId];
      }
    }

    const activeNums = seq.slice(0, idx + 1).map(parseNodeNum).filter((n) => n !== null);
    const n = Math.max(chain.length, 1);

    let out = `
      <defs>
        <marker id="fp-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-amber)" />
        </marker>
        <marker id="fp-short" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-green)" />
        </marker>
      </defs>
    `;

    out += `<text x="390" y="34" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="11.5">Chuỗi con trỏ chuyển tiếp của ${esc(state.selectedCarId)} (${chain.length} nút · ${Math.max(0, chain.length - 1)} bước chuyển tiếp)</text>`;

    const boxW = 148, boxH = 126;
    const gap = n <= 3 ? 64 : 38;
    const totalW = n * boxW + (n - 1) * gap;
    const startX = (780 - totalW) / 2;
    const boxY = 104;

    const centers = [];
    chain.forEach((nid, i) => {
      const bx = startX + i * (boxW + gap);
      const isFinal = i === chain.length - 1;
      const isFirst = i === 0;
      const isReached = activeNums.includes(nid);
      centers.push({ nid, x: bx, cx: bx + boxW / 2, y: boxY });

      const borderCol = isFinal
        ? "var(--viz-green)"
        : isReached
          ? "var(--viz-amber)"
          : "var(--viz-edge)";

      // Outer Process/Node Box (Slide 16–17 style)
      out += `
        <rect x="${bx}" y="${boxY}" width="${boxW}" height="${boxH}" rx="10" fill="var(--viz-node-bg)" stroke="${borderCol}" stroke-width="${isReached || isFinal ? 2.5 : 1.5}" />
        <text x="${bx + boxW / 2}" y="${boxY + 24}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="13" font-weight="700">Nút ${nid}</text>
        <text x="${bx + boxW / 2}" y="${boxY + 41}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-body)" font-size="10.5">${isFirst && isFinal ? "Vị trí gốc & hiện tại" : isFirst ? "Nút khởi tạo" : isFinal ? "Vị trí hiện tại" : "Nút trung gian"}</text>
      `;

      // Stub symbols inside node box (exact Slide 16–17 Server stub / Client stub visual)
      const sy = boxY + 80;
      if (isFinal) {
        // Server stub -> Entity (Ô tô)
        out += `
          <polygon points="${bx + 18},${sy - 11} ${bx + 34},${sy - 11} ${bx + 34},${sy + 11} ${bx + 18},${sy + 11} ${bx + 24},${sy}" fill="var(--color-card-elevated)" stroke="var(--viz-green)" stroke-width="1.6" />
          <line x1="${bx + 34}" y1="${sy}" x2="${bx + 54}" y2="${sy}" stroke="var(--viz-green)" stroke-width="2" />
          <rect x="${bx + 54}" y="${sy - 20}" width="78" height="40" rx="14" fill="rgba(34,197,94,0.16)" stroke="var(--viz-green)" stroke-width="2" />
          <text x="${bx + 93}" y="${sy - 2}" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="11" font-weight="700">${esc(state.selectedCarId)}</text>
          <text x="${bx + 93}" y="${sy + 12}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="8.8">${car ? esc(car.access_address.split(":")[0]) : ""}</text>
        `;
      } else {
        // Server stub — Client stub pair (SSP)
        out += `
          <polygon points="${bx + 22},${sy - 11} ${bx + 42},${sy - 11} ${bx + 42},${sy + 11} ${bx + 22},${sy + 11} ${bx + 29},${sy}" fill="var(--color-card-elevated)" stroke="var(--viz-sky)" stroke-width="1.6" />
          <line x1="${bx + 42}" y1="${sy}" x2="${bx + 102}" y2="${sy}" stroke="var(--viz-purple)" stroke-width="2" />
          <polygon points="${bx + 102},${sy - 11} ${bx + 118},${sy - 11} ${bx + 126},${sy} ${bx + 118},${sy + 11} ${bx + 102},${sy + 11}" fill="var(--color-card-elevated)" stroke="var(--viz-amber)" stroke-width="1.6" />
          <text x="${bx + 74}" y="${sy + 28}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="9.5">Server → Client stub</text>
        `;
      }
    });

    // Forwarding pointer arrows between consecutive nodes
    for (let i = 0; i < centers.length - 1; i++) {
      const a = centers[i];
      const b = centers[i + 1];
      const isLit = i < activeNums.length - 1;
      const y = boxY + 80;
      out += `
        <line x1="${a.x + boxW}" y1="${y}" x2="${b.x - 4}" y2="${y}" stroke="${isLit ? "var(--viz-amber)" : "var(--viz-purple)"}" stroke-width="${isLit ? 3 : 2}" stroke-dasharray="${isLit ? "0" : "5 3"}" marker-end="url(#fp-arr)" />
        <text x="${(a.x + boxW + b.x) / 2}" y="${y - 10}" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-heading)" font-size="10" font-weight="700">#${i + 1}</text>
      `;
    }

    // Dashed return / shortcut arc (Slide 17a & 17b!)
    if (centers.length >= 2) {
      const first = centers[0];
      const last = centers[centers.length - 1];
      const arcY = boxY + boxH + 74;
      out += `
        <path d="M ${last.cx} ${boxY + boxH + 4} Q 390 ${arcY + 34} ${first.cx} ${boxY + boxH + 6}" fill="none" stroke="var(--viz-green)" stroke-width="2.2" stroke-dasharray="6 5" marker-end="url(#fp-short)" opacity="${done ? 1 : 0.35}" />
        <text x="390" y="${arcY + 14}" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="11" font-weight="600">Trả về vị trí hiện tại (${car ? esc(car.access_address) : ""}) · Client có thể thiết lập shortcut</text>
      `;
    } else {
      out += `<text x="390" y="302" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-body)" font-size="12.5">Xe chưa di chuyển — hãy bấm Nút 9, 17, 25 bên phải (hoặc "Chạy Yêu cầu 3") để xem chuỗi con trỏ!</text>`;
    }

    return out;
  }

  // --- 3. HOME-BASED (Slide 19–20: Home Agent Triangle Steps 1–4) ---
  function buildHomeBasedSvg() {
    const d = state.data;
    const car = d.cars[state.selectedCarId];
    const startNode = Number($("lookup-start-node").value);
    const { done } = currentProgress();
    if (!car) return "";

    const homeId = car.home_node_id;
    const currId = car.current_node_id;
    const sameClientHome = startNode === homeId;
    const atHome = currId === homeId;

    const pHome = { x: 165, y: 120 };
    const pClient = { x: 615, y: 120 };
    const pPresent = { x: 390, y: 300 };

    let out = `
      <defs>
        <marker id="hb-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-amber)" />
        </marker>
        <marker id="hb-sky" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-sky)" />
        </marker>
        <marker id="hb-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-green)" />
        </marker>
      </defs>
    `;

    // Step 1 & 2 between Client and Home (if Client != Home)
    if (!sameClientHome) {
      out += `
        <path d="M ${pClient.x - 84} ${pClient.y - 16} Q 390 44 ${pHome.x + 84} ${pHome.y - 16}" fill="none" stroke="var(--viz-amber)" stroke-width="2.5" marker-end="url(#hb-amber)" />
        <text x="390" y="42" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-heading)" font-size="11" font-weight="700">1. Gửi yêu cầu tìm ${esc(state.selectedCarId)} tới Home</text>

        <path d="M ${pHome.x + 84} ${pHome.y + 18} Q 390 174 ${pClient.x - 84} ${pClient.y + 18}" fill="none" stroke="var(--viz-sky)" stroke-width="2.2" stroke-dasharray="5 4" marker-end="url(#hb-sky)" opacity="${done ? 1 : 0.45}" />
        <text x="390" y="190" text-anchor="middle" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10.5" font-weight="600">2. Home trả care-of: Nút ${currId} (${esc(car.access_address.split(":")[0])})</text>
      `;
    }

    // Step 3: Home -> Present Location (Tunnel / Forward)
    if (!atHome) {
      out += `
        <path d="M ${pHome.x + 25} ${pHome.y + 42} Q 238 258 ${pPresent.x - 104} ${pPresent.y - 6}" fill="none" stroke="var(--viz-amber)" stroke-width="2.5" marker-end="url(#hb-amber)" />
        <text x="132" y="246" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-heading)" font-size="10.5" font-weight="700">${sameClientHome ? "1–2. Home chuyển" : "3. Chuyển gói tin"}</text>
        <text x="132" y="261" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10">tới Nút ${currId}</text>
      `;

      // Step 4: Direct packets Client -> Present Location
      if (!sameClientHome) {
        out += `
          <path d="M ${pClient.x - 25} ${pClient.y + 42} Q 542 258 ${pPresent.x + 104} ${pPresent.y - 6}" fill="none" stroke="var(--viz-green)" stroke-width="2.5" stroke-dasharray="6 4" marker-end="url(#hb-green)" opacity="${done ? 1 : 0.4}" />
          <text x="648" y="246" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10.5" font-weight="700">4. Gói tin sau</text>
          <text x="648" y="261" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10">gửi trực tiếp Nút ${currId}</text>
        `;
      }
    }

    // Box: Home Location (Home Agent)
    out += `
      <rect x="${pHome.x - 84}" y="${pHome.y - 40}" width="168" height="80" rx="10" fill="var(--viz-node-bg)" stroke="var(--viz-sky)" stroke-width="2.6" />
      <text x="${pHome.x}" y="${pHome.y - 14}" text-anchor="middle" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10.5" font-weight="700">HOME AGENT (NÚT GỐC)</text>
      <text x="${pHome.x}" y="${pHome.y + 7}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="14" font-weight="700">Nút ${homeId}${sameClientHome ? " · Client" : ""}</text>
      <text x="${pHome.x}" y="${pHome.y + 25}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="9.5">Lưu: ${esc(state.selectedCarId)} → Nút ${currId}</text>
    `;

    // Box: Client Location (if different from Home)
    if (!sameClientHome) {
      out += `
        <rect x="${pClient.x - 84}" y="${pClient.y - 40}" width="168" height="80" rx="10" fill="var(--viz-node-bg)" stroke="var(--viz-amber)" stroke-width="2.4" />
        <text x="${pClient.x}" y="${pClient.y - 14}" text-anchor="middle" fill="var(--viz-amber)" font-family="var(--font-heading)" font-size="10.5" font-weight="700">CLIENT (NÚT HỎI)</text>
        <text x="${pClient.x}" y="${pClient.y + 7}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="14" font-weight="700">Nút ${startNode}</text>
        <text x="${pClient.x}" y="${pClient.y + 25}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="9.5">Tìm ${esc(state.selectedCarId)}</text>
      `;
    } else {
      out += `
        <rect x="${pClient.x - 84}" y="${pClient.y - 34}" width="168" height="68" rx="10" fill="var(--color-card)" stroke="var(--color-border)" stroke-dasharray="5 4" />
        <text x="${pClient.x}" y="${pClient.y - 4}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-body)" font-size="11.5">Client đang là Nút gốc (${homeId})</text>
        <text x="${pClient.x}" y="${pClient.y + 15}" text-anchor="middle" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10">Đổi Nút hỏi = 9 hoặc 17</text>
        <text x="${pClient.x}" y="${pClient.y + 27}" text-anchor="middle" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10">để xem đủ 4 bước tam giác</text>
      `;
    }

    // Box: Host's Present Location
    out += `
      <rect x="${pPresent.x - 102}" y="${pPresent.y - 40}" width="204" height="80" rx="10" fill="var(--viz-node-bg)" stroke="var(--viz-green)" stroke-width="2.8" />
      <text x="${pPresent.x}" y="${pPresent.y - 14}" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10.5" font-weight="700">VỊ TRÍ HIỆN TẠI CỦA Ô TÔ</text>
      <text x="${pPresent.x}" y="${pPresent.y + 7}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="14" font-weight="700">Nút ${currId} · ${esc(state.selectedCarId)}</text>
      <text x="${pPresent.x}" y="${pPresent.y + 26}" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10.5">${esc(car.access_address)}</text>
    `;

    return out;
  }

  // --- 4. DHT - CHORD (Slide 21–24: True Clockwise 0..31 Ring + K boxes + Successor Arcs) ---
  function buildChordRingSvg() {
    const d = state.data;
    const selCar = d.cars[state.selectedCarId];
    const startNode = Number($("lookup-start-node").value);
    const { seq, idx } = currentProgress();
    const activeNums = seq.slice(0, idx + 1).map(parseNodeNum).filter((n) => n !== null);

    const cx = 390, cy = 198, R = 136;
    const ringSize = d.chord_ring_size || 32;

    const ptOnRing = (id, radius = R) => {
      const angle = (id / ringSize) * Math.PI * 2 - Math.PI / 2;
      return { x: cx + radius * Math.cos(angle), y: cy + radius * Math.sin(angle), angle };
    };

    let out = `
      <defs>
        <marker id="ch-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-amber)" />
        </marker>
        <marker id="ch-key" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-sky)" />
        </marker>
      </defs>
    `;

    // Main Chord identifier circle (0..31)
    out += `<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="var(--viz-edge)" stroke-width="2.2" />`;

    // 32 tick marks around circle (just like Slide 27!)
    for (let k = 0; k < ringSize; k++) {
      const p1 = ptOnRing(k, R - 4);
      const p2 = ptOnRing(k, R + 4);
      const isMajor = k % 8 === 0;
      out += `<line x1="${p1.x.toFixed(1)}" y1="${p1.y.toFixed(1)}" x2="${p2.x.toFixed(1)}" y2="${p2.y.toFixed(1)}" stroke="var(--viz-edge)" stroke-width="${isMajor ? 1.8 : 0.9}" opacity="${isMajor ? 0.75 : 0.35}" />`;
      if (isMajor) {
        const pl = ptOnRing(k, R - 16);
        out += `<text x="${pl.x.toFixed(1)}" y="${(pl.y + 3).toFixed(1)}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="9.5">${k}</text>`;
      }
    }

    // Center summary (Slide 22–24)
    out += `
      <text x="${cx}" y="${cy - 18}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.5">VÒNG ĐỊNH DANH CHORD</text>
      <text x="${cx}" y="${cy}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="12" font-weight="700">m = 5 (0 → 31)</text>
      <text x="${cx}" y="${cy + 18}" text-anchor="middle" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10.8" font-weight="600">${selCar ? `lookup(K${selCar.chord_key}) từ N${startNode}` : ""}</text>
      <text x="${cx}" y="${cy + 34}" text-anchor="middle" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10">${selCar ? `succ(${selCar.chord_key}) = Nút ${selCar.chord_responsible_node}` : ""}</text>
    `;

    // Clockwise curved Successor lookup arcs inside the ring (exact Slide 24 visual!)
    if (activeNums.length >= 2) {
      for (let i = 0; i < activeNums.length - 1; i++) {
        const a = ptOnRing(activeNums[i], R - 10);
        const b = ptOnRing(activeNums[i + 1], R - 10);
        const midX = (a.x + b.x) / 2 + (cx - (a.x + b.x) / 2) * 0.34;
        const midY = (a.y + b.y) / 2 + (cy - (a.y + b.y) / 2) * 0.34;
        out += `<path d="M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${midX.toFixed(1)} ${midY.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}" fill="none" stroke="var(--viz-amber)" stroke-width="2.8" marker-end="url(#ch-arr)" />`;
      }
    }

    // Plot key boxes [K<key>] outside the ring pointing to succ(key) (Slide 21–24 style!)
    const usedKeySlots = {};
    Object.entries(d.cars).forEach(([cid, c]) => {
      const k = c.chord_key;
      const resp = c.chord_responsible_node;
      const isSel = cid === state.selectedCarId;
      const slotIdx = usedKeySlots[resp] || 0;
      usedKeySlots[resp] = slotIdx + 1;

      const keyPt = ptOnRing(k, R + (isSel ? 94 : 62) + slotIdx * 24);
      const nodePt = ptOnRing(resp, R + 12);
      const boxCol = isSel ? "var(--viz-amber)" : "var(--viz-sky)";
      const label = isSel ? `K${k} (${cid})` : `K${k}`;
      const bw = isSel ? 94 : 40;

      out += `
        <line x1="${keyPt.x.toFixed(1)}" y1="${keyPt.y.toFixed(1)}" x2="${nodePt.x.toFixed(1)}" y2="${nodePt.y.toFixed(1)}" stroke="${boxCol}" stroke-width="${isSel ? 1.8 : 1.1}" stroke-dasharray="${isSel ? "0" : "3 3"}" marker-end="url(#ch-key)" opacity="${isSel ? 1 : 0.6}" />
        <rect x="${(keyPt.x - bw / 2).toFixed(1)}" y="${(keyPt.y - 10).toFixed(1)}" width="${bw}" height="20" rx="4" fill="var(--color-card)" stroke="${boxCol}" stroke-width="${isSel ? 2 : 1.2}" />
        <text x="${keyPt.x.toFixed(1)}" y="${(keyPt.y + 3.5).toFixed(1)}" text-anchor="middle" fill="${boxCol}" font-family="var(--font-heading)" font-size="9.5" font-weight="700">${esc(label)}</text>
      `;
    });

    // Plot the 4 Chord nodes N3, N9, N17, N25 at exact angular positions
    d.sorted_node_ids.forEach((nid) => {
      const p = ptOnRing(nid, R);
      const lbl = ptOnRing(nid, R + 24);
      const isResp = selCar && selCar.chord_responsible_node === nid;
      const isHit = activeNums.includes(nid);
      const isStart = nid === startNode;
      const fill = isResp ? "var(--viz-green)" : isHit ? "var(--viz-amber)" : "var(--viz-sky)";

      if (isHit && activeNums[activeNums.length - 1] === nid) {
        out += `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="15" fill="none" stroke="var(--viz-amber)" stroke-width="2" class="svg-pulse" />`;
      }

      out += `
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="10.5" fill="${fill}" stroke="var(--color-background)" stroke-width="2.5" />
        <text x="${lbl.x.toFixed(1)}" y="${(lbl.y + 4).toFixed(1)}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="12" font-weight="700">N${nid}${isStart ? "*" : ""}</text>
      `;
    });

    out += `<text x="20" y="376" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10">N3: (25,3] · N9: (3,9] · N17: (9,17] · N25: (17,25]  |  * = Nút bắt đầu tìm</text>`;
    return out;
  }

  // --- 5. HIERARCHICAL (Slide 28–29: Nested Domains + Directory Record Slots + Up/Down Arrows) ---
  function buildHierarchicalDomainSvg() {
    const d = state.data;
    const selCar = d.cars[state.selectedCarId];
    const { seq, idx } = currentProgress();
    const activeSlice = seq.slice(0, idx + 1);

    const coords = {
      ROOT: { x: 390, y: 68, title: "ROOT · dir(T)" },
      DIR_A: { x: 215, y: 174, title: "DIR_A · Bắc" },
      DIR_B: { x: 565, y: 174, title: "DIR_B · Nam" },
      NODE_3: { x: 125, y: 298, title: "Nút 3" },
      NODE_9: { x: 305, y: 298, title: "Nút 9" },
      NODE_17: { x: 475, y: 298, title: "Nút 17" },
      NODE_25: { x: 655, y: 298, title: "Nút 25" },
    };

    const edges = [
      ["ROOT", "DIR_A"],
      ["ROOT", "DIR_B"],
      ["DIR_A", "NODE_3"],
      ["DIR_A", "NODE_9"],
      ["DIR_B", "NODE_17"],
      ["DIR_B", "NODE_25"],
    ];

    let out = `
      <defs>
        <marker id="hi-up" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-amber)" />
        </marker>
        <marker id="hi-down" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--viz-green)" />
        </marker>
      </defs>
    `;

    // Nested Dashed Domain Enclosures (exact Slide 28 aesthetic!)
    out += `
      <rect x="28" y="16" width="724" height="348" rx="44" fill="rgba(56,189,248,0.03)" stroke="var(--viz-edge)" stroke-width="1.4" stroke-dasharray="6 5" />
      <text x="56" y="36" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.5">Top-level Domain T (Toàn mạng)</text>

      <rect x="52" y="114" width="322" height="236" rx="28" fill="rgba(56,189,248,0.05)" stroke="var(--viz-sky)" stroke-width="1.3" stroke-dasharray="5 4" opacity="0.7" />
      <text x="72" y="133" fill="var(--viz-sky)" font-family="var(--font-heading)" font-size="10">Subdomain ZONE_A</text>

      <rect x="406" y="114" width="322" height="236" rx="28" fill="rgba(34,197,94,0.05)" stroke="var(--viz-green)" stroke-width="1.3" stroke-dasharray="5 4" opacity="0.7" />
      <text x="615" y="133" fill="var(--viz-green)" font-family="var(--font-heading)" font-size="10">Subdomain ZONE_B</text>
    `;

    // Tree edges
    edges.forEach(([pId, cId]) => {
      const a = coords[pId], b = coords[cId];
      const rec = d.directory_tree[pId]?.records?.[state.selectedCarId];
      const isPtr = rec === cId;
      out += `<line x1="${a.x}" y1="${a.y + 22}" x2="${b.x}" y2="${b.y - 24}" stroke="${isPtr ? "var(--viz-green)" : "var(--viz-edge)"}" stroke-width="${isPtr ? 2.4 : 1.4}" opacity="${isPtr ? 0.9 : 0.45}" />`;
    });

    // Animated Lookup Path matching Slide 29:
    // Upward (miss -> parent) = curved dashed amber arrow
    // Downward (hit -> child) = thick solid green arrow
    if (seq.length >= 2 && coords[seq[0]]) {
      for (let i = 0; i < seq.length - 1; i++) {
        const a = coords[seq[i]];
        const b = coords[seq[i + 1]];
        if (!a || !b) continue;
        const isLit = i < activeSlice.length - 1;
        const goingUp = a.y > b.y;
        if (goingUp) {
          const cxMid = (a.x + b.x) / 2 - 28;
          const cyMid = (a.y + b.y) / 2 - 12;
          out += `<path d="M ${a.x - 14} ${a.y - 16} Q ${cxMid} ${cyMid} ${b.x - 20} ${b.y + 18}" fill="none" stroke="var(--viz-amber)" stroke-width="${isLit ? 2.8 : 1.8}" stroke-dasharray="5 4" stroke-opacity="${isLit ? 1 : 0.3}" marker-end="url(#hi-up)" />`;
        } else {
          const cxMid = (a.x + b.x) / 2 + 28;
          const cyMid = (a.y + b.y) / 2 - 8;
          out += `<path d="M ${a.x + 14} ${a.y + 18} Q ${cxMid} ${cyMid} ${b.x + 16} ${b.y - 22}" fill="none" stroke="var(--viz-green)" stroke-width="${isLit ? 3.2 : 1.8}" stroke-opacity="${isLit ? 1 : 0.3}" marker-end="url(#hi-down)" />`;
        }
      }
    }

    // Draw Directory & Leaf Nodes with Slide 29 mini record-slot indicator!
    Object.entries(coords).forEach(([id, c]) => {
      const dnode = d.directory_tree[id];
      const hasRec = dnode && dnode.records && state.selectedCarId in dnode.records;
      const isLeaf = id.startsWith("NODE_");
      const isCarHere = isLeaf && selCar && `NODE_${selCar.current_node_id}` === id;
      const isHit = activeSlice.includes(id);

      let stroke = "var(--viz-edge)";
      if (hasRec) stroke = "var(--viz-sky)";
      if (isHit) stroke = "var(--viz-amber)";
      if (isCarHere) stroke = "var(--viz-green)";

      if (isLeaf) {
        // Dashed leaf domain circle + inner node
        out += `<circle cx="${c.x}" cy="${c.y}" r="36" fill="none" stroke="${isCarHere ? "var(--viz-green)" : "var(--viz-edge)"}" stroke-dasharray="3 3" opacity="0.55" />`;
      }

      out += `
        <circle cx="${c.x}" cy="${c.y}" r="24" fill="var(--viz-node-bg)" stroke="${stroke}" stroke-width="${isHit || isCarHere ? 2.8 : 1.7}" />
      `;

      // Record slot miniature glyph inside circle (Slide 29: [|] = has record, filled black/green rect = entity at leaf)
      if (isCarHere) {
        out += `<rect x="${c.x - 6}" y="${c.y - 8}" width="12" height="16" rx="2" fill="var(--viz-green)" />`;
      } else if (hasRec) {
        out += `
          <rect x="${c.x - 9}" y="${c.y - 7}" width="18" height="14" rx="2" fill="none" stroke="var(--viz-sky)" stroke-width="1.4" />
          <line x1="${c.x - 3}" y1="${c.y - 7}" x2="${c.x - 3}" y2="${c.y + 7}" stroke="var(--viz-sky)" stroke-width="1.2" />
          <line x1="${c.x + 3}" y1="${c.y - 7}" x2="${c.x + 3}" y2="${c.y + 7}" stroke="var(--viz-sky)" stroke-width="1.2" />
        `;
      } else {
        out += `<text x="${c.x}" y="${c.y + 4}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10">∅</text>`;
      }

      const labelY = isLeaf ? c.y + 49 : c.y - 31;
      out += `<text x="${c.x}" y="${labelY}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="11" font-weight="700">${c.title}${isCarHere ? " (" + esc(state.selectedCarId) + ")" : ""}</text>`;
    });

    out += `<text x="390" y="381" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10">Nét đứt vàng: không có bản ghi → lên cha  |  Nét liền xanh: có bản ghi → xuống con</text>`;
    return out;
  }

  // --------------------------------------------------------------------------
  // Trace Box & Comparison Dashboard
  // --------------------------------------------------------------------------

  function renderTraceBox() {
    const r = state.activeLookup;
    const strip = $("contacted-strip");
    const badges = $("trace-badges");
    const steps = $("trace-steps");

    if (!r) {
      strip.innerHTML = "";
      badges.innerHTML = "";
      steps.innerHTML = "<li>Nhấn 'Mô phỏng tìm kiếm' để xem chi tiết từng bước.</li>";
      return;
    }

    const bd = r.directory_nodes_contacted > 0
      ? ` (${r.network_nodes_contacted}N+${r.directory_nodes_contacted}D)`
      : "";

    badges.innerHTML = `
      <span class="badge ${r.found ? "badge-green" : ""}">${r.found ? esc(r.access_address) : "Không thấy"}</span>
      <span class="badge badge-amber mono">${r.total_nodes_contacted} nút${bd}</span>
      <span class="badge badge-sky mono">${r.hops} hops</span>
    `;

    strip.innerHTML = (r.contacted_sequence || [])
      .map((lbl, i, arr) => {
        const last = i === arr.length - 1 && r.found;
        const chip = `<span class="hop-chip${last ? " hop-target" : ""}">${esc(lbl)}</span>`;
        return i < arr.length - 1 ? `${chip}<span class="hop-arrow" aria-hidden="true">→</span>` : chip;
      })
      .join("");

    steps.innerHTML = (r.steps || []).map((s) => `<li>${esc(s.trim())}</li>`).join("");
  }

  function renderComparisonSection() {
    const d = state.data;
    const comp = d.last_comparison;
    const req3 = d.req3_report;
    const tbody = $("comparison-tbody");

    if (!comp || !comp.results || !comp.results.length) {
      tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--color-muted-foreground);padding:18px;">Nhấn <strong>"So sánh cả 5 phương pháp"</strong> hoặc <strong>"Chạy Yêu cầu 3"</strong> để xem bảng và biểu đồ đối chiếu.</td></tr>`;
      $("chart-legend").innerHTML = "";
      $("comparison-chart").innerHTML = `<text x="320" y="132" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="12.5">Chưa có dữ liệu so sánh</text>`;
      return;
    }

    $("comparison-caption").textContent =
      `Tìm ${comp.car_id} từ Nút ${comp.start_node} — bấm vào từng dòng để xem mô phỏng trực tiếp phía trên`;

    tbody.innerHTML = "";
    comp.results.forEach((r) => {
      const tr = document.createElement("tr");
      if (state.activeLookup && state.activeLookup.method === r.method) tr.className = "row-active";
      tr.tabIndex = 0;

      const cnt = r.directory_nodes_contacted > 0
        ? `${r.total_nodes_contacted} (${r.network_nodes_contacted}N+${r.directory_nodes_contacted}D)`
        : String(r.total_nodes_contacted);

      tr.innerHTML = `
        <td><strong>${esc(r.method)}</strong></td>
        <td class="num">${esc(cnt)}</td>
        <td class="num">${r.hops}</td>
        <td class="path-cell">${esc((r.contacted_sequence || []).join(" → "))}</td>
        <td class="mono">${esc(getComplexity(r.method))}</td>
      `;

      const activate = () => {
        const mapped = methodKeyFromResultName(r.method);
        state.activeSim = mapped.sim;
        if (mapped.bm) state.bmMode = mapped.bm;
        renderMethodTabs();
        playLookupAnimation(r);
        renderComparisonSection();
      };
      tr.addEventListener("click", activate);
      tr.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate();
        }
      });
      tbody.appendChild(tr);
    });

    if (state.activeScenario === "multi" && req3) renderMultiChart(req3);
    else if (state.activeScenario === "scaling" && req3) renderScalingChart(req3);
    else renderSingleChart(comp);
  }

  function renderSingleChart(comp) {
    $("chart-title").textContent = `Số nút liên hệ — Tìm ${comp.car_id} từ Nút ${comp.start_node}`;
    $("chart-legend").innerHTML = `
      <span class="legend-item"><span class="swatch" style="background:var(--viz-green)"></span>Tối ưu nhất</span>
      <span class="legend-item"><span class="swatch" style="background:var(--viz-sky)"></span>Trung bình</span>
      <span class="legend-item"><span class="swatch" style="background:var(--viz-amber)"></span>Cao</span>
    `;
    const items = comp.results;
    const maxV = Math.max(6, ...items.map((r) => r.total_nodes_contacted));
    const minV = Math.min(...items.map((r) => r.total_nodes_contacted));
    const W = 640, H = 265, padL = 40, padR = 16, padT = 22, padB = 46;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const step = plotW / items.length;
    const bw = Math.min(50, step * 0.56);

    let svg = "";
    for (let yv = 0; yv <= maxV; yv++) {
      const y = padT + plotH - (yv / maxV) * plotH;
      svg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--color-border)" />`;
      svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.5">${yv}</text>`;
    }

    items.forEach((r, idx) => {
      const cx = padL + step * idx + step / 2;
      const bh = (r.total_nodes_contacted / maxV) * plotH;
      const by = padT + plotH - bh;
      const col = r.total_nodes_contacted === minV ? "var(--viz-green)" : r.total_nodes_contacted >= 4 ? "var(--viz-amber)" : "var(--viz-sky)";
      svg += `
        <rect x="${cx - bw / 2}" y="${by}" width="${bw}" height="${bh}" rx="4" fill="${col}" />
        <text x="${cx}" y="${by - 6}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="11.5" font-weight="700">${r.total_nodes_contacted}</text>
        <text x="${cx}" y="${H - 18}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.2">${esc(shortLabel(r.method))}</text>
      `;
    });
    $("comparison-chart").innerHTML = svg;
  }

  function renderMultiChart(req3) {
    $("chart-title").textContent = "YC 3: So sánh qua 3 điểm hỏi (CAR-01 ở Nút 25)";
    const series = [
      { key: "from_node_3", label: "Từ Nút 3 (Home)", color: "var(--viz-sky)" },
      { key: "from_node_17", label: "Từ Nút 17 (Cùng vùng)", color: "var(--viz-green)" },
      { key: "from_node_9", label: "Từ Nút 9 (Khác vùng)", color: "var(--viz-amber)" },
    ];
    $("chart-legend").innerHTML = series
      .map((s) => `<span class="legend-item"><span class="swatch" style="background:${s.color}"></span>${s.label}</span>`)
      .join("");

    const cats = req3.scenarios.from_node_3.map((r) => shortLabel(r.method));
    const maxV = 6, W = 640, H = 265, padL = 38, padR = 14, padT = 22, padB = 46;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const gw = plotW / cats.length;
    const bw = Math.min(19, (gw - 14) / 3);

    let svg = "";
    for (let yv = 0; yv <= maxV; yv++) {
      const y = padT + plotH - (yv / maxV) * plotH;
      svg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--color-border)" />`;
      svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.5">${yv}</text>`;
    }

    cats.forEach((cat, ci) => {
      const gx = padL + ci * gw + gw / 2;
      series.forEach((s, si) => {
        const val = req3.scenarios[s.key][ci].total_nodes_contacted;
        const bx = gx + (si - 1) * (bw + 3) - bw / 2;
        const bh = (val / maxV) * plotH;
        const by = padT + plotH - bh;
        svg += `
          <rect x="${bx}" y="${by}" width="${bw}" height="${bh}" rx="3" fill="${s.color}" />
          <text x="${bx + bw / 2}" y="${by - 5}" text-anchor="middle" fill="var(--color-foreground)" font-family="var(--font-heading)" font-size="9.8" font-weight="700">${val}</text>
        `;
      });
      svg += `<text x="${gx}" y="${H - 18}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10">${esc(cat)}</text>`;
    });
    $("comparison-chart").innerHTML = svg;
  }

  function renderScalingChart(req3) {
    $("chart-title").textContent = "YC 3: Biến thiên số nút liên hệ theo số bước di chuyển";
    const lines = [
      { prefix: "Forwarding", label: "Forwarding O(k)", color: "var(--viz-amber)", dash: "" },
      { prefix: "Home-based", label: "Home-based O(1)", color: "var(--viz-green)", dash: "" },
      { prefix: "DHT", label: "DHT-Chord", color: "var(--viz-purple)", dash: 'stroke-dasharray="6 4"' },
      { prefix: "Hierarchical", label: "Hierarchical", color: "var(--viz-rose)", dash: "" },
      { prefix: "Broadcast", label: "Broadcast O(N)", color: "var(--viz-sky)", dash: "" },
    ];
    $("chart-legend").innerHTML = lines
      .map((l) => `<span class="legend-item"><span class="swatch" style="background:${l.color}"></span>${l.label}</span>`)
      .join("");

    const pts = req3.scaling_by_moves;
    const maxV = 6, W = 640, H = 265, padL = 74, padR = 78, padT = 22, padB = 46;
    const plotW = W - padL - padR, plotH = H - padT - padB;

    let svg = "";
    for (let yv = 0; yv <= maxV; yv++) {
      const y = padT + plotH - (yv / maxV) * plotH;
      svg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--color-border)" />`;
      svg += `<text x="${padL - 10}" y="${y + 4}" text-anchor="end" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.5">${yv}</text>`;
    }

    const xs = pts.map((_, idx) => padL + (idx / Math.max(1, pts.length - 1)) * plotW);
    pts.forEach((p, idx) => {
      svg += `<text x="${xs[idx]}" y="${H - 18}" text-anchor="middle" fill="var(--color-muted-foreground)" font-family="var(--font-heading)" font-size="10.2">${p.moves} lần (→ Nút ${p.current_node})</text>`;
    });

    lines.forEach((line, li) => {
      const shift = li === 1 ? -2.5 : li === 2 ? 3 : 0;
      const coords = pts.map((p, idx) => {
        const key = Object.keys(p.counts).find((k) => k.startsWith(line.prefix));
        const val = key ? p.counts[key] : 0;
        return { x: xs[idx], y: padT + plotH - (val / maxV) * plotH + shift };
      });
      svg += `<polyline points="${coords.map((c) => `${c.x},${c.y}`).join(" ")}" fill="none" stroke="${line.color}" stroke-width="2.5" ${line.dash} />`;
      coords.forEach((c) => {
        svg += `<circle cx="${c.x}" cy="${c.y}" r="4.2" fill="${line.color}" stroke="var(--color-card)" stroke-width="1.4" />`;
      });
    });
    $("comparison-chart").innerHTML = svg;
  }

  // --------------------------------------------------------------------------
  // Actions
  // --------------------------------------------------------------------------

  async function runLookupForActiveSim(animate = true) {
    if (!state.selectedCarId || !state.data?.cars[state.selectedCarId]) return;
    const method = activeApiMethod();
    const startNode = method === "forwarding"
      ? state.data.cars[state.selectedCarId].home_node_id
      : Number($("lookup-start-node").value);
    const multicastGroup = method === "multicast" ? ($("lookup-multicast-group").value || null) : null;

    try {
      const res = await api("/api/lookup", {
        method: "POST",
        body: JSON.stringify({
          method,
          car_id: state.selectedCarId,
          start_node_id: startNode,
          multicast_group: multicastGroup,
        }),
      });
      state.data = res.state;
      renderStatus();
      if (animate) {
        playLookupAnimation(res.result);
      } else {
        stopAnim();
        state.activeLookup = res.result;
        state.animStepIdx = (res.result.contacted_sequence || []).length - 1;
        renderLectureSvg();
        renderTraceBox();
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleMoveCar(carId, targetNodeId) {
    try {
      const res = await api(`/api/cars/${encodeURIComponent(carId)}/move`, {
        method: "POST",
        body: JSON.stringify({ target_node_id: targetNodeId }),
      });
      applyState(res.state);
      const m = res.migration;
      showToast(`${carId}: Nút ${m.from_node} → Nút ${m.to_node} (${m.new_address})`);
      await runLookupForActiveSim(true);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleDeleteCar() {
    const cid = state.selectedCarId;
    if (!cid) return;
    try {
      const res = await api(`/api/cars/${encodeURIComponent(cid)}`, { method: "DELETE" });
      applyState(res.state);
      showToast(`Đã xóa ${cid}.`);
      await runLookupForActiveSim(false);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleCompareAll() {
    if (!state.selectedCarId) return;
    const startNode = Number($("lookup-start-node").value);
    try {
      const res = await api("/api/compare", {
        method: "POST",
        body: JSON.stringify({ car_id: state.selectedCarId, start_node_id: startNode }),
      });
      state.activeScenario = "current";
      syncScenarioTabs();
      state.data = res.state;
      renderAll();
      await runLookupForActiveSim(true);
      showToast(`Đã so sánh cả 5 phương pháp cho ${state.selectedCarId} từ Nút ${startNode}.`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleRunReq3() {
    const btn = $("btn-run-req3");
    btn.disabled = true;
    try {
      const res = await api("/api/simulate-req3", { method: "POST" });
      state.selectedCarId = "CAR-01";
      $("lookup-start-node").value = "3";
      state.activeSim = "forwarding";
      state.activeScenario = "multi";
      syncScenarioTabs();
      state.data = res.state;
      renderAll();
      const fpRes = res.report.scenarios.from_node_3.find((x) => x.method === "Forwarding Pointers");
      if (fpRes) playLookupAnimation(fpRes);
      renderComparisonSection();
      showToast("Hoàn tất Yêu cầu 3: CAR-01 di chuyển 3 → 9 → 17 → 25 & so sánh 5 phương pháp!");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  async function handleReset() {
    try {
      const res = await api("/api/reset", { method: "POST" });
      stopAnim();
      state.selectedCarId = "CAR-01";
      state.activeScenario = "current";
      syncScenarioTabs();
      applyState(res.state);
      await runLookupForActiveSim(false);
      showToast("Đã đặt lại trạng thái ban đầu.");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function syncScenarioTabs() {
    document.querySelectorAll("#scenario-switcher [data-scenario]").forEach((b) => {
      const act = b.dataset.scenario === state.activeScenario;
      b.classList.toggle("active", act);
      b.setAttribute("aria-selected", String(act));
    });
  }

  function openAddModal() {
    $("add-car-error").classList.add("hidden");
    $("add-car-form").reset();
    $("add-car-modal").classList.remove("hidden");
    $("input-car-id").focus();
  }

  function closeAddModal() {
    $("add-car-modal").classList.add("hidden");
    $("btn-open-add-modal").focus();
  }

  async function handleAddCar(e) {
    e.preventDefault();
    const errEl = $("add-car-error");
    errEl.classList.add("hidden");
    const carId = $("input-car-id").value.trim().toUpperCase();
    const model = $("input-car-model").value.trim();
    const plate = $("input-car-plate").value.trim();
    const nodeId = Number($("input-car-node").value);

    if (!carId || !model || !plate) {
      errEl.textContent = "Vui lòng nhập đầy đủ Định danh, Dòng xe và Biển số.";
      errEl.classList.remove("hidden");
      return;
    }
    try {
      const res = await api("/api/cars", {
        method: "POST",
        body: JSON.stringify({ car_id: carId, model, license_plate: plate, initial_node_id: nodeId }),
      });
      state.selectedCarId = res.car.car_id;
      applyState(res.state);
      closeAddModal();
      await runLookupForActiveSim(false);
      showToast(`Đã thêm ${res.car.car_id} tại Nút ${res.car.current_node_id}.`);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  function toggleTheme() {
    const html = document.documentElement;
    const next = html.getAttribute("data-theme") === "light" ? "dark" : "light";
    html.setAttribute("data-theme", next);
    $("btn-theme-toggle").setAttribute("aria-pressed", String(next === "light"));
    $("icon-sun").classList.toggle("hidden", next === "light");
    $("icon-moon").classList.toggle("hidden", next === "dark");
    renderLectureSvg();
    renderComparisonSection();
  }

  function bindEvents() {
    document.querySelectorAll(".mtab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeSim = btn.dataset.sim;
        renderMethodTabs();
        runLookupForActiveSim(true);
      });
    });

    document.querySelectorAll("#bm-toggle .mini-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.bmMode = btn.dataset.bm;
        renderMethodTabs();
        runLookupForActiveSim(true);
      });
    });

    $("lookup-start-node").addEventListener("change", () => runLookupForActiveSim(true));
    $("lookup-multicast-group").addEventListener("change", () => {
      if (state.activeSim === "broadcast" && state.bmMode === "multicast") runLookupForActiveSim(true);
    });

    $("btn-run-active-method").addEventListener("click", () => runLookupForActiveSim(true));
    $("btn-compare-all").addEventListener("click", handleCompareAll);
    $("btn-run-req3").addEventListener("click", handleRunReq3);
    $("btn-reset").addEventListener("click", handleReset);
    $("btn-delete-selected").addEventListener("click", handleDeleteCar);
    $("btn-theme-toggle").addEventListener("click", toggleTheme);

    document.querySelectorAll("#scenario-switcher [data-scenario]").forEach((b) => {
      b.addEventListener("click", () => {
        const sc = b.dataset.scenario;
        if ((sc === "multi" || sc === "scaling") && !state.data?.req3_report) {
          handleRunReq3();
          return;
        }
        state.activeScenario = sc;
        syncScenarioTabs();
        renderComparisonSection();
      });
    });

    $("btn-open-add-modal").addEventListener("click", openAddModal);
    $("btn-close-modal").addEventListener("click", closeAddModal);
    $("btn-cancel-modal").addEventListener("click", closeAddModal);
    $("add-car-form").addEventListener("submit", handleAddCar);
    $("add-car-modal").addEventListener("click", (e) => {
      if (e.target === $("add-car-modal")) closeAddModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("add-car-modal").classList.contains("hidden")) closeAddModal();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    init().catch((err) => showToast(`Lỗi kết nối: ${err.message}`, true));
  });
})();
