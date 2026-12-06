const MOCK_EVENTS = [
  {
    event_id: "demo-ev-01",
    register_id: "kassa-1",
    cashier_id: "Kassir A (SINTETIK)",
    type: "bypass_scan",
    ts_end: "2026-12-04T10:12:00Z",
    confidence: 0.89,
    zone_path: ["red"],
    queue_count: null,
    pos_status: "Chekda yo'q",
    item_label: "Tovar blobi #14 (SINTETIK)",
    amount_uzs: 42000,
    review_status: "yangi",
    verdict: null,
    synthetic: true
  },
  {
    event_id: "demo-ev-02",
    register_id: "kassa-2",
    cashier_id: "Kassir B (SINTETIK)",
    type: "queue_long",
    ts_end: "2026-12-04T11:30:00Z",
    confidence: 0.92,
    zone_path: [],
    queue_count: 6,
    pos_status: "N/A",
    item_label: "Navbat 6 kishi (SINTETIK)",
    amount_uzs: 0,
    review_status: "yangi",
    verdict: null,
    synthetic: true
  }
];

export class ApiClient {
  constructor() {
    this.mode = "DEMO"; // DEMO | SIMULYATSIYA | REAL
    this.token = null;
    this.mockEvents = [...MOCK_EVENTS];
  }

  async checkBackend() {
    try {
      const res = await fetch("/health");
      if (res.ok) {
        const data = await res.json();
        this.mode = "REAL";
        return data;
      }
    } catch {
      this.mode = "DEMO";
    }
    return { status: "demo", accuracy_status: "hali o'lchanmagan" };
  }

  async getEvents() {
    try {
      const res = await fetch("/api/v2/events?limit=50");
      if (res.ok) {
        const data = await res.json();
        if (data.items && data.items.length > 0) return data.items;
      }
    } catch {
      // fallback to demo
    }
    return this.mockEvents;
  }

  async getRegisters() {
    try {
      const res = await fetch("/api/v1/registers");
      if (res.ok) return await res.json();
    } catch {
      // fallback
    }
    return {
      accuracy_status: "hali o'lchanmagan",
      registers: [
        { register_id: "kassa-1", status: "alert", bypass_count: 1, current_queue: 2, pos_mismatch_count: 1, synthetic: true },
        { register_id: "kassa-2", status: "warning", bypass_count: 0, current_queue: 6, pos_mismatch_count: 0, synthetic: true },
        { register_id: "kassa-3", status: "normal", bypass_count: 0, current_queue: 1, pos_mismatch_count: 0, synthetic: true }
      ]
    };
  }

  async getShiftRatings() {
    try {
      const res = await fetch("/api/v1/shifts/rating");
      if (res.ok) return (await res.json()).ratings;
    } catch {
      // fallback
    }
    return [
      { register_id: "kassa-1", score: 88, grade: "B", bypass_scan_count: 1, queue_long_count: 0, pos_mismatch_count: 1 },
      { register_id: "kassa-2", score: 96, grade: "A", bypass_scan_count: 0, queue_long_count: 1, pos_mismatch_count: 0 },
      { register_id: "kassa-3", score: 100, grade: "A", bypass_scan_count: 0, queue_long_count: 0, pos_mismatch_count: 0 }
    ];
  }

  async submitPilot(payload) {
    try {
      const res = await fetch("/api/v1/pilots", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (res.ok) return await res.json();
    } catch {
      // offline demo fallback
    }
    return { status: "DEMO_SAQLANDI", id: Math.floor(Math.random() * 900 + 100), store_name: payload.store_name };
  }

  async triggerSimulator(scenario, registerId) {
    this.mode = "SIMULYATSIYA";
    const mapLegacy = {
      normal_scan: "normal_scan",
      bypass_scan: "bypass_scan",
      queue_long: "queue_long",
      pos_mismatch: "pos_mismatch",
      frequent_bypass: "bypass_scan",
      two_items_one_scan: "bypass_scan",
      cashier_shift: "normal_scan",
      rush_hour: "queue_long"
    };
    const backendScenario = mapLegacy[scenario] || "bypass_scan";
    try {
      const res = await fetch("/api/v1/simulator/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: backendScenario, register_id: registerId })
      });
      if (res.ok) return await res.json();
    } catch {
      // fallback
    }
    this.mockEvents.unshift({
      event_id: `sim-${Date.now()}`,
      register_id: registerId,
      cashier_id: "Simulyator (SINTETIK)",
      type: backendScenario,
      ts_end: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
      confidence: 0.87,
      zone_path: backendScenario === "queue_long" ? [] : ["red"],
      queue_count: backendScenario === "queue_long" ? 6 : null,
      review_status: "yangi",
      verdict: null,
      synthetic: true
    });
    return { scenario, hmac_verified: true, synthetic: true };
  }

  reviewEventLocalOrRemote(eventId, verdict, comment) {
    const ev = this.mockEvents.find((e) => e.event_id === eventId);
    if (ev) {
      ev.review_status = "tekshirildi";
      ev.verdict = verdict;
      ev.review_comment = comment;
    }
    return { event_id: eventId, verdict, status: "tekshirildi" };
  }
}
