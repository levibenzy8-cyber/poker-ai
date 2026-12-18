// Poker Probability Coach: front end. Plain JavaScript, no build step.
// Every number on screen comes from the Python API in api/server.py.

const RANKS = "23456789TJQKA";
const SUITS = "shdc";
const SUIT_SYM = { s: "♠", h: "♥", d: "♦", c: "♣" };
const $ = (id) => document.getElementById(id);
const pct = (x, d = 1) => `${(100 * x).toFixed(d)}%`;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
  return res.json();
}

function cardEl(code, { big = false } = {}) {
  const el = document.createElement("div");
  const r = code[0] === "T" ? "10" : code[0];
  const s = code[1];
  el.className = `card${big ? " big" : ""}${s === "h" || s === "d" ? " red" : ""}`;
  el.innerHTML = `<span class="r">${r}</span><span class="s">${SUIT_SYM[s]}</span>`;
  return el;
}
function backEl(big = false) {
  const el = document.createElement("div");
  el.className = `card back${big ? " big" : ""}`;
  return el;
}
function leducCardEl(rank) {
  const el = document.createElement("div");
  el.className = "card big leduc";
  el.innerHTML = `<span class="r">${rank}</span><span class="s">♠</span>`;
  return el;
}
function renderCards(container, codes, opts) {
  container.innerHTML = "";
  codes.forEach((c) => container.appendChild(cardEl(c, opts)));
}

// ------------------------------------------------------------------ tabs
document.querySelectorAll("#tabs button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === btn.dataset.tab));
    if (btn.dataset.tab === "trainer" && !trainer.spot) nextSpot();
    if (btn.dataset.tab === "solver" && !solverLoaded) runKuhn();
  });
});

// ============================================================= HAND LAB
const lab = {
  slots: { hero: [null, null], villain: [null, null], board: [null, null, null, null, null] },
  active: ["hero", 0],
  villainRandom: false,
};

function usedCards() {
  return [...lab.slots.hero, ...lab.slots.villain, ...lab.slots.board].filter(Boolean);
}

function renderLab() {
  for (const group of ["hero", "villain", "board"]) {
    const box = $(`${group}-slots`);
    box.innerHTML = "";
    lab.slots[group].forEach((code, i) => {
      const isActive = lab.active[0] === group && lab.active[1] === i;
      if (group === "villain" && lab.villainRandom) {
        box.appendChild(backEl());
        return;
      }
      let el;
      if (code) {
        el = document.createElement("div");
        el.className = `slot-filled${isActive ? " active" : ""}`;
        el.appendChild(cardEl(code));
        el.title = "click to remove";
        el.onclick = () => { lab.slots[group][i] = null; lab.active = [group, i]; renderLab(); updateEquity(); };
      } else {
        el = document.createElement("div");
        el.className = `slot${isActive ? " active" : ""}`;
        el.textContent = "+";
        el.onclick = () => { lab.active = [group, i]; renderLab(); };
      }
      box.appendChild(el);
    });
  }
  $("villain-random").classList.toggle("on", lab.villainRandom);
  // picker
  const used = new Set(usedCards());
  const picker = $("picker");
  picker.innerHTML = "";
  for (const s of SUITS) {
    for (const r of [...RANKS].reverse()) {
      const code = r + s;
      const b = document.createElement("button");
      b.className = `mini${s === "h" || s === "d" ? " red" : ""}`;
      b.innerHTML = `${r === "T" ? "10" : r}<span>${SUIT_SYM[s]}</span>`;
      b.disabled = used.has(code);
      b.onclick = () => pickCard(code);
      picker.appendChild(b);
    }
  }
}

function pickCard(code) {
  const [group, i] = lab.active;
  lab.slots[group][i] = code;
  // move to the next empty slot, in a natural order: hero, villain, board
  const order = [["hero", 0], ["hero", 1], ["villain", 0], ["villain", 1],
    ["board", 0], ["board", 1], ["board", 2], ["board", 3], ["board", 4]]
    .filter(([g]) => !(g === "villain" && lab.villainRandom));
  const next = order.find(([g, j]) => !lab.slots[g][j]);
  if (next) lab.active = next;
  renderLab();
  updateEquity();
}

$("villain-random").onclick = () => {
  lab.villainRandom = !lab.villainRandom;
  lab.slots.villain = [null, null];
  if (lab.active[0] === "villain") lab.active = ["board", 0];
  renderLab();
  updateEquity();
};
$("lab-clear").onclick = () => {
  lab.slots = { hero: [null, null], villain: [null, null], board: [null, null, null, null, null] };
  lab.active = ["hero", 0];
  renderLab();
  updateEquity();
};
$("lab-example").onclick = () => {
  lab.villainRandom = false;
  lab.slots = { hero: ["Ah", "Kh"], villain: ["Qs", "Qd"], board: ["7h", "2h", "9c", null, null] };
  lab.active = ["board", 3];
  renderLab();
  updateEquity();
};

let equitySeq = 0;
async function updateEquity() {
  const hero = lab.slots.hero.filter(Boolean);
  const villain = lab.slots.villain.filter(Boolean);
  const board = lab.slots.board.filter(Boolean);
  const boardOk = [0, 3, 4, 5].includes(board.length);
  $("hero-hand").textContent = "";
  $("villain-hand").textContent = "";
  if (hero.length < 2 || (!lab.villainRandom && villain.length < 2) || !boardOk) {
    $("eq-meta").textContent = hero.length < 2 ? "Pick your two cards."
      : (!lab.villainRandom && villain.length < 2) ? "Pick the villain's two cards, or switch to a random hand."
      : "The board needs 0, 3, 4 or 5 cards.";
    setBars(null);
    $("outs-block").classList.add("hidden");
    return;
  }
  const seq = ++equitySeq;
  $("eq-meta").textContent = "Calculating…";
  try {
    const r = await api("/api/equity", { hero, villain: lab.villainRandom ? null : villain, board, iterations: 30000 });
    if (seq !== equitySeq) return;
    setBars(r);
    const se = r.method === "exact" ? "" : ` · ±${(196 * r.std_error[0]).toFixed(1)} pts (95%)`;
    $("eq-meta").textContent = `${r.method === "exact" ? "Exact" : "Monte Carlo"}: ${r.trials.toLocaleString()} boards${se}`;
    $("hero-hand").textContent = r.hero_hand || "";
    $("villain-hand").textContent = r.villain_hand || "";
    renderOuts(r, board.length);
  } catch (e) {
    $("eq-meta").textContent = e.message;
  }
}

function setBars(r) {
  if (!r) {
    $("eq-hero").textContent = "–"; $("eq-villain").textContent = "–";
    $("eq-bar-hero").style.width = "0"; $("eq-bar-tie").style.width = "0";
    return;
  }
  $("eq-hero").textContent = pct(r.equity[0]);
  $("eq-villain").textContent = pct(r.equity[1]);
  $("eq-bar-hero").style.width = pct(r.win[0], 3);
  $("eq-bar-tie").style.width = pct(r.tie[0], 3);
}

function renderOuts(r, boardLen) {
  const box = $("outs-block");
  if (!r.improving && !r.outs) { box.classList.add("hidden"); return; }
  let html = "";
  if (r.outs) {
    const o = r.outs;
    const street = boardLen === 3 ? "by the river (2 cards)" : "on the river";
    const rule = boardLen === 3 ? "× 4" : "× 2";
    html += `<h4>${o.behind ? "Your outs" : "Cards that keep you ahead"}: ${o.count}</h4>
      <div>${o.cards || "none"}</div>
      <div class="cmp">
        <span>Rule of 2 and 4 (${o.count} ${rule})</span><b>${pct(o.rule, 0)}</b>
        <span>Exact chance to hit ${street}</span><b>${pct(o.exact_by_river)}</b>
      </div>`;
    if (boardLen === 3) html += `<div class="eq-meta" style="margin-top:6px">Equity differs from the hit chance when some outs aren't clean, or you can also win without hitting.</div>`;
  }
  if (r.improving && Object.keys(r.improving).length) {
    html += `<h4 style="margin-top:12px">Cards that improve your hand</h4>`;
    for (const [name, cards] of Object.entries(r.improving)) {
      html += `<div><b>${name}</b> (${cards.split(" ").length}): <span class="muted">${cards}</span></div>`;
    }
  }
  box.innerHTML = html;
  box.classList.remove("hidden");
}

// ============================================================ TRAINER
const trainer = { spot: null, answered: false, streak: 0, correct: 0, total: 0, errSum: 0 };

async function nextSpot() {
  trainer.answered = false;
  $("t-reveal").classList.add("hidden");
  $("t-fold").disabled = $("t-call").disabled = false;
  const s = await api("/api/trainer/spot");
  trainer.spot = s;
  renderCards($("t-hero"), s.hero, { big: true });
  renderCards($("t-villain"), s.villain);
  renderCards($("t-board"), s.board);
  $("t-street").textContent = `Board · ${s.street}`;
  $("t-pot").textContent = `$${s.pot_before_bet}`;
  $("t-bet").textContent = `$${s.bet}`;
  $("t-hero-hand").textContent = `· ${s.hero_hand}`;
  $("t-villain-hand").textContent = `· ${s.villain_hand}`;
}

function answerSpot(choice) {
  if (trainer.answered || !trainer.spot) return;
  trainer.answered = true;
  $("t-fold").disabled = $("t-call").disabled = true;
  const s = trainer.spot, a = s.answer;
  const guess = $("t-guess").value / 100;
  const right = choice === a.best;
  trainer.total++;
  if (right) { trainer.correct++; trainer.streak++; } else trainer.streak = 0;
  trainer.errSum += Math.abs(guess - a.equity);
  $("t-streak").textContent = trainer.streak;
  $("t-correct").textContent = trainer.correct;
  $("t-total").textContent = trainer.total;
  $("t-err").textContent = `${(100 * trainer.errSum / trainer.total).toFixed(1)} pts`;

  const cardsToCome = s.street === "flop" ? 2 : 1;
  const box = $("t-reveal");
  box.className = `reveal ${right ? "good" : "bad"}`;
  box.innerHTML = `
    <div class="verdict">${right ? "✓ Correct" : "✗ Not this time"}: ${a.best.toUpperCase()} is +EV</div>
    <div class="kv">
      <span>Your estimate</span><b>${pct(guess, 0)}</b>
      <span>Real equity (exact)</span><b>${pct(a.equity)}</b>
      <span>Outs · rule of ${cardsToCome === 2 ? 4 : 2}</span><b>${a.outs} → ~${pct(a.rule_estimate, 0)}</b>
      <span>Pot odds (equity needed)</span><b>${pct(a.pot_odds)}</b>
      <span>EV of calling</span><b>${a.ev_call >= 0 ? "+" : "−"}$${Math.abs(a.ev_call).toFixed(2)}</b>
    </div>
    <pre>${a.explanation}</pre>`;
}
$("t-fold").onclick = () => answerSpot("fold");
$("t-call").onclick = () => answerSpot("call");
$("t-next").onclick = nextSpot;
$("t-guess").oninput = (e) => ($("t-guess-val").textContent = `${e.target.value}%`);

// ============================================================== DRILLS
// Generated in the browser so they're instant. Same formulas as engine/odds.py.
const choose = (n, k) => { let r = 1; for (let i = 0; i < k; i++) r = r * (n - i) / (i + 1); return r; };
const hitProb = (outs, unseen, k) => 1 - choose(unseen - outs, k) / choose(unseen, k);
const rand = (arr) => arr[Math.floor(Math.random() * arr.length)];

function makeQuestion() {
  const kind = rand(["potodds", "potodds", "hit", "ev", "outs"]);
  if (kind === "potodds") {
    const pot = rand([20, 30, 40, 50, 60, 80, 100, 120, 150, 200]);
    const frac = rand([0.25, 1 / 3, 0.5, 2 / 3, 0.75, 1, 1.5, 2]);
    const bet = Math.round(pot * frac);
    const ans = bet / (pot + 2 * bet);
    return {
      q: `Pot is $${pot}. Villain bets $${bet}. What equity do you need to call?`,
      ans, positive: true, max: 1, fmt: (x) => pct(x, 0), why: `${bet} / (${pot} + ${bet} + ${bet}) = ${pct(ans, 1)}`,
      wrong: [bet / (pot + bet), bet / pot, (bet / (pot + 2 * bet)) * 1.5, bet / (pot + 3 * bet)],
    };
  }
  if (kind === "hit") {
    const draws = [[4, "gutshot"], [8, "open-ended straight draw"], [9, "flush draw"], [12, "flush draw + overcard"], [15, "flush + straight draw"]];
    const [outs, name] = rand(draws);
    const flop = Math.random() < 0.6;
    const ans = flop ? hitProb(outs, 47, 2) : outs / 46;
    return {
      q: `${name[0].toUpperCase() + name.slice(1)} (${outs} outs) on the ${flop ? "flop" : "turn"}. Chance to hit by the river?`,
      ans, positive: true, max: 1, fmt: (x) => pct(x, 0),
      why: flop ? `1 − (${47 - outs}/47)(${46 - outs}/46) = ${pct(ans)} (rule of 4: ${outs * 4}%)` : `${outs}/46 = ${pct(ans)} (rule of 2: ${outs * 2}%)`,
      wrong: [ans * 0.5, ans * 1.6, ans + 0.12, ans - 0.1],
    };
  }
  if (kind === "ev") {
    const pot = rand([60, 80, 100, 120, 150]);
    const bet = Math.round(pot * rand([0.5, 0.75, 1]));
    const eq = rand([0.2, 0.25, 0.3, 0.35, 0.4, 0.5]);
    const ans = eq * (pot + 2 * bet) - bet;
    const money = (x) => `${x >= 0 ? "+" : "−"}$${Math.abs(x).toFixed(0)}`;
    return {
      q: `Pot $${pot}, villain bets $${bet}, you have ${pct(eq, 0)} equity. EV of calling?`,
      ans, fmt: money, why: `${eq} × ${pot + 2 * bet} − ${bet} = ${money(ans)}`,
      wrong: [eq * (pot + bet) - bet, eq * pot - bet, eq * (pot + 2 * bet), -ans + 5],
    };
  }
  // outs
  const spots = [
    ["You hold A♥K♥ on 7♥ 2♥ 9♣. Flush outs?", 9],
    ["You hold 8♠9♠ on 6♦ 7♣ K♥. Open-ended straight outs?", 8],
    ["You hold 5♦6♦ on 8♣ 9♥ K♠. Gutshot outs?", 4],
    ["You hold J♣J♦ vs. a set on the flop. Outs to make quads or a better full house? (just the J's)", 2],
    ["You hold A♠Q♠ on 9♠ 8♠ 2♥ vs. two pair. Outs (flush only)?", 9],
    ["You hold T♥J♥ on Q♥ 9♥ 2♣. Flush + open-ended straight outs?", 15],
  ];
  const [q, ans] = rand(spots);
  return { q, ans, positive: true, fmt: (x) => `${Math.round(x)}`, why: `${ans} outs`, wrong: [ans - 1, ans + 2, ans + 4, ans - 3, ans * 2] };
}

const drill = { running: false, score: 0, timer: null, left: 60, best: +localStorage.getItem("drillBest") || 0 };
$("d-best").textContent = drill.best;

function showQuestion() {
  const q = makeQuestion();
  $("d-question").textContent = q.q;
  const fmtAns = q.fmt(q.ans);
  const options = [fmtAns];
  for (const w of q.wrong) {
    const f = q.fmt(w);
    if (q.positive && !(w > 0 && w < (q.max ?? Infinity))) continue;
    if (!options.includes(f) && options.length < 4) options.push(f);
  }
  let tries = 0;
  while (options.length < 4 && tries++ < 50) {
    const f = q.fmt(q.ans * (0.4 + 1.4 * Math.random()));
    if (!options.includes(f)) options.push(f);
  }
  options.sort(() => Math.random() - 0.5);
  const box = $("d-options");
  box.innerHTML = "";
  options.forEach((opt) => {
    const b = document.createElement("button");
    b.textContent = opt;
    b.onclick = () => {
      if (!drill.running) return;
      if (opt === fmtAns) {
        drill.score++;
        b.classList.add("right");
        $("d-feedback").textContent = `✓ ${q.why}`;
      } else {
        b.classList.add("wrong");
        $("d-feedback").textContent = `✗ ${q.why}`;
      }
      $("d-score").textContent = drill.score;
      setTimeout(() => drill.running && showQuestion(), opt === fmtAns ? 350 : 1400);
    };
    box.appendChild(b);
  });
}

$("d-start").onclick = () => {
  clearInterval(drill.timer);
  drill.running = true; drill.score = 0; drill.left = 60;
  $("d-score").textContent = "0"; $("d-timer").textContent = "60"; $("d-feedback").textContent = "";
  $("d-start").textContent = "Restart";
  showQuestion();
  drill.timer = setInterval(() => {
    drill.left--;
    $("d-timer").textContent = drill.left;
    if (drill.left <= 0) {
      clearInterval(drill.timer);
      drill.running = false;
      if (drill.score > drill.best) { drill.best = drill.score; localStorage.setItem("drillBest", drill.best); }
      $("d-best").textContent = drill.best;
      $("d-question").textContent = `Time! You scored ${drill.score}.`;
      $("d-options").innerHTML = "";
      $("d-start").textContent = "Go again";
    }
  }, 1000);
};

// ========================================================== PLAY THE BOT
const play = { table: null, view: null };
const ACTION_LABEL = (a, facing) => ({ f: "Fold", c: facing ? "Call" : "Check", r: facing ? "Raise" : "Bet" }[a]);

function renderPlay(v) {
  play.view = v;
  const you = $("p-you"), bot = $("p-bot"), board = $("p-board");
  you.innerHTML = ""; bot.innerHTML = ""; board.innerHTML = "";
  you.appendChild(leducCardEl(v.your_card));
  bot.appendChild(v.done ? leducCardEl(v.bot_card) : backEl(true));
  if (v.board) board.appendChild(leducCardEl(v.board));
  else { const s = document.createElement("div"); s.className = "slot"; s.style.cssText = "width:78px;height:110px"; s.textContent = "?"; board.appendChild(s); }
  $("p-pot").textContent = v.pot;
  $("p-you-put").textContent = `· in: ${v.you_put}`;
  $("p-bot-put").textContent = `· in: ${v.bot_put}`;
  $("p-total").textContent = (v.session_total >= 0 ? "+" : "") + v.session_total;
  $("p-hands").textContent = v.hand_number;

  const facing = (v.history[v.history.length - 1] || "").endsWith("r");
  const actions = $("p-actions");
  actions.innerHTML = "";
  v.legal.forEach((a) => {
    const b = document.createElement("button");
    b.className = `action ${{ f: "fold", c: "call", r: "raise" }[a]}`;
    b.textContent = ACTION_LABEL(a, facing);
    b.onclick = () => act(a);
    actions.appendChild(b);
  });

  const log = $("p-log");
  log.innerHTML = "";
  const first = document.createElement("div");
  first.className = "log-line dealer";
  first.textContent = `Hand ${v.hand_number}: you're ${v.your_seat === 0 ? "first" : "second"} to act. Ante 1 each.`;
  log.appendChild(first);
  const probsText = (p, label) => label + Object.entries(p).map(([k, x]) => `${{ f: "fold", c: "check/call", r: "bet/raise" }[k]} ${pct(x, 0)}`).join(" · ");
  v.log.forEach((e) => {
    const d = document.createElement("div");
    d.className = `log-line ${e.who}`;
    if (e.who === "dealer") d.textContent = e.text;
    else {
      d.innerHTML = `<b>${e.who === "you" ? "You" : "Bot"}</b> ${e.text}`;
      const extra = e.who === "bot" ? e.probs && probsText(e.probs, "bot's mix here: ") : v.done && e.gto && probsText(e.gto, "equilibrium here: ");
      if (extra) d.innerHTML += `<div class="probs">${extra}</div>`;
    }
    log.appendChild(d);
  });
  if (v.done) {
    const d = document.createElement("div");
    const r = v.result;
    d.className = `log-line result ${r > 0 ? "win" : r < 0 ? "lose" : ""}`;
    d.textContent = r > 0 ? `You win ${r} chips` : r < 0 ? `You lose ${-r} chips` : "Split pot";
    log.appendChild(d);
  }
  log.scrollTop = log.scrollHeight;
  $("p-new").textContent = v.done ? "Deal next hand" : "Hand in progress…";
  $("p-new").disabled = !v.done;
}

async function act(a) {
  try { renderPlay(await api("/api/leduc/act", { table_id: play.table, action: a })); }
  catch (e) { alert(e.message); }
}
$("p-new").onclick = async () => {
  const v = await api(`/api/leduc/new${play.table ? `?table_id=${play.table}` : ""}`, {});
  play.table = v.table_id;
  renderPlay(v);
};

// ============================================================== SOLVER
const STEPS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000];
let solverLoaded = false, solverSeq = 0;
const KUHN_LABELS = {
  "J": "P1 holds J, first to act", "Q": "P1 holds Q, first to act", "K": "P1 holds K, first to act",
  "Jp": "P2 holds J, P1 checked", "Qp": "P2 holds Q, P1 checked", "Kp": "P2 holds K, P1 checked",
  "Jb": "P2 holds J, facing a bet", "Qb": "P2 holds Q, facing a bet", "Kb": "P2 holds K, facing a bet",
  "Jpb": "P1 holds J, check then bet", "Qpb": "P1 holds Q, check then bet", "Kpb": "P1 holds K, check then bet",
};
async function runKuhn() {
  solverLoaded = true;
  const n = STEPS[$("s-iter").value];
  $("s-iter-val").textContent = n.toLocaleString();
  const seq = ++solverSeq;
  const r = await api(`/api/kuhn?iterations=${n}`);
  if (seq !== solverSeq) return;
  $("s-value").textContent = r.value.toFixed(4);
  $("s-expl").textContent = r.exploitability.toFixed(4);
  const order = ["J", "Q", "K", "Jp", "Qp", "Kp", "Jb", "Qb", "Kb", "Jpb", "Qpb", "Kpb"];
  let html = `<table class="strat"><tr><th>Situation</th><th>Bet / call</th></tr>`;
  for (const k of order) {
    const p = r.policy[k][1];
    html += `<tr><td>${KUHN_LABELS[k]}</td><td><div class="bar-cell"><div class="mini-bar"><div style="width:${pct(p, 1)}"></div></div><b>${pct(p, 0)}</b></div></td></tr>`;
  }
  $("s-table").innerHTML = html + "</table>";
}
$("s-iter").oninput = runKuhn;

// ---------------------------------------------------------------- start
renderLab();
