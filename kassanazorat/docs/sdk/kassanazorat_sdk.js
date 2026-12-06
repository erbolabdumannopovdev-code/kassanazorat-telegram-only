export class KassaNazoratJS {
  constructor(baseUrl, accessToken = "") {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.accessToken = accessToken;
  }

  async listEvents(limit = 50) {
    const res = await fetch(`${this.baseUrl}/api/v2/events?limit=${limit}`, {
      headers: this.accessToken ? { Authorization: `Bearer ${this.accessToken}` } : {}
    });
    return res.json();
  }
}
