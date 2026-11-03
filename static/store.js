/* Lightweight client store and job transport.
 * Framework-agnostic on purpose: one place for job polling and reactive state.
 */
(function () {
  function createStore(initial) {
    let state = Object.assign({}, initial);
    const listeners = new Set();
    return {
      get() { return state; },
      set(patch) {
        state = Object.assign({}, state, patch);
        listeners.forEach(fn => fn(state));
      },
      subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); }
    };
  }

  class JobClient {
    constructor(fetcher) {
      this.fetcher = fetcher || ((url, opts) => fetch(url, opts));
    }
    async get(id) {
      const response = await this.fetcher(`/api/job/${id}`);
      let data = {};
      try { data = await response.json(); } catch (err) { data = { status: 'error', error: 'invalid server response' }; }
      return { ok: response.ok, status: response.status, data };
    }
    async submit(url, options) {
      const response = await this.fetcher(url, options);
      let data = {};
      try { data = await response.json(); } catch (err) { data = { error: 'invalid server response' }; }
      return { ok: response.ok, status: response.status, data };
    }
  }

  window.BurnwatchStore = { createStore };
  window.JobClient = new JobClient();
})();
