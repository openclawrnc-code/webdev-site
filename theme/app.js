// app.js — থিম টগল + সাইট-সার্চ (কোনো নির্ভরতা নেই)
(function () {
  'use strict';
  const root = document.documentElement;
  const saved = localStorage.getItem('theme');
  const systemDark = matchMedia('(prefers-color-scheme: dark)').matches;
  if (saved === 'dark' || saved === 'light') root.dataset.theme = saved;
  else root.dataset.theme = systemDark ? 'dark' : 'light';

  const btn = document.querySelector('[data-theme-toggle]');
  if (btn) {
    const label = () => {
      const dark = root.dataset.theme === 'dark';
      btn.textContent = dark ? '☀ হালকা' : '☾ গাঢ়';
      btn.setAttribute('aria-label', dark ? 'হালকা থিমে যান' : 'গাঢ় থিমে যান');
    };
    label();
    btn.addEventListener('click', () => {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      root.dataset.theme = next;
      localStorage.setItem('theme', next);
      label();
    });
  }

  const input = document.querySelector('#q');
  const list = document.querySelector('#results');
  const status = document.querySelector('#status');
  if (input && list) {
    let index = null;
    const load = async () => {
      if (index) return index;
      const base = document.body.dataset.base || '';
      const res = await fetch(base + '/search-index.json');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      index = await res.json();
      return index;
    };
    const render = (items, q) => {
      list.textContent = '';
      for (const it of items) {
        const li = document.createElement('li');
        const a = document.createElement('a');
        a.href = (document.body.dataset.base || '') + it.url;
        a.textContent = it.title;
        const small = document.createElement('small');
        small.textContent = it.summary;
        li.append(a, small);
        list.append(li);
      }
      if (status) status.textContent = q ? items.length + 'টি ফলাফল' : '';
    };
    let timer;
    input.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const q = input.value.trim().toLowerCase();
        if (!q) { render([], ''); return; }
        try {
          const data = await load();
          render(data.filter(it => (it.title + ' ' + it.summary + ' ' + (it.tags || []).join(' ')).toLowerCase().includes(q)).slice(0, 30), q);
        } catch (e) {
          if (status) status.textContent = 'সার্চ ইন্ডেক্স আনা যায়নি';
        }
      }, 150);
    });
  }
})();
