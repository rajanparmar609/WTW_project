const API_BASE_URL = 'https://wtw-project.onrender.com/api/v1';

const state = {
  keywords: [],
  locations: [],
  currentJobId: null,
  businesses: [],
  pollTimer: null,
  originName: '',
  originCoords: null,
};

const el = {};

function initElements() {
  el.connBadge = document.getElementById('conn-badge');
  el.statusText = document.getElementById('sidebar-status-text');
  el.substatus = document.getElementById('sidebar-substatus');
  el.kwInput = document.getElementById('kw-input');
  el.btnAddKw = document.getElementById('btn-add-kw');
  el.kwTags = document.getElementById('kw-tags');
  el.locInput = document.getElementById('loc-input');
  el.btnAddLoc = document.getElementById('btn-add-loc');
  el.locTags = document.getElementById('loc-tags');
  el.optFast = document.getElementById('opt-fast');
  el.optEmail = document.getElementById('opt-email');
  el.optPhone = document.getElementById('opt-phone');
  el.optLatlng = document.getElementById('opt-latlng');
  el.optDelay = document.getElementById('opt-delay');
  el.optMax = document.getElementById('opt-max');
  el.resultsCount = document.getElementById('results-count');
  el.processBanner = document.getElementById('process-banner');
  el.btnClear = document.getElementById('btn-clear');
  el.btnCsv = document.getElementById('btn-csv');
  el.btnExcel = document.getElementById('btn-excel');
  el.btnStart = document.getElementById('btn-start');
  el.tableFilter = document.getElementById('table-filter');
  el.originInput = document.getElementById('origin-input');
  el.btnCalcDist = document.getElementById('btn-calc-dist');
  el.tableBody = document.getElementById('table-body');
  el.mapPanel = document.getElementById('map-panel');
  el.mapTitle = document.getElementById('map-place-title');
  el.mapAddr = document.getElementById('map-place-addr');
  el.mapLink = document.getElementById('map-external-link');
  el.mapFrame = document.getElementById('map-frame');
  el.btnCloseMap = document.getElementById('btn-close-map');
  el.btnFullMap = document.getElementById('btn-full-map');
  el.btnRefs = document.getElementById('btn-refs');
  el.refsModal = document.getElementById('refs-modal');
  el.btnCloseRefs = document.getElementById('btn-close-refs');
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text == null ? '' : String(text);
  return div.innerHTML;
}

async function apiJson(path, options = {}) {
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  const text = await resp.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
  return data;
}

async function checkHealth() {
  try {
    await apiJson('/health');
    el.connBadge.textContent = 'Connected';
    el.connBadge.className = 'badge badge-ok';
    return true;
  } catch {
    el.connBadge.textContent = 'Backend Offline';
    el.connBadge.className = 'badge badge-err';
    return false;
  }
}

function renderTags() {
  el.kwTags.innerHTML = state.keywords
    .map((k, i) => `<span class="tag-pill">${escapeHtml(k)} <button data-type="kw" data-idx="${i}">×</button></span>`)
    .join('');
  el.locTags.innerHTML = state.locations
    .map((l, i) => `<span class="tag-pill">${escapeHtml(l)} <button data-type="loc" data-idx="${i}">×</button></span>`)
    .join('');

  document.querySelectorAll('.tag-pill button').forEach(btn => {
    btn.addEventListener('click', () => {
      const idx = parseInt(btn.dataset.idx, 10);
      if (btn.dataset.type === 'kw') state.keywords.splice(idx, 1);
      else state.locations.splice(idx, 1);
      saveLocal();
      renderTags();
    });
  });
}

function addKeyword(val) {
  const v = (val || el.kwInput.value).trim();
  if (!v) return;
  if (!state.keywords.includes(v)) state.keywords.push(v);
  el.kwInput.value = '';
  saveLocal();
  renderTags();
}

function addLocation(val) {
  const v = (val || el.locInput.value).trim();
  if (!v) return;
  if (!state.locations.includes(v)) state.locations.push(v);
  el.locInput.value = '';
  saveLocal();
  renderTags();
}

function saveLocal() {
  chrome.storage.local.set({
    bra_keywords: state.keywords,
    bra_locations: state.locations,
    bra_last_job_id: state.currentJobId,
  });
}

function formatRating(place) {
  if (place.rating != null) {
    return `${place.rating} ★`;
  }
  if (place.verification_status === 'verified') return 'No rating (Verified)';
  if (place.verification_status === 'partial') return 'No rating (Partial)';
  return 'Not rated';
}

function renderTable() {
  const q = el.tableFilter.value.trim().toLowerCase();
  const rows = state.businesses.filter(b => {
    if (!q) return true;
    const hay = [
      b.keyword,
      b.location,
      b.company_name,
      b.category,
      b.website,
      b.phone,
      b.email,
      b.formatted_address || b.address,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return hay.includes(q);
  });

  el.resultsCount.textContent = rows.length;
  const hasData = state.businesses.length > 0;
  el.btnCsv.disabled = !hasData;
  el.btnExcel.disabled = !hasData;

  if (rows.length === 0) {
    el.tableBody.innerHTML = '<tr><td colspan="14" class="empty-cell">No results found.</td></tr>';
    return;
  }

  el.tableBody.innerHTML = rows
    .map((b, idx) => {
      const addr = b.formatted_address || b.address || 'Not available';
      const placeQuery = `${b.company_name || ''} ${b.formatted_address || b.address || b.location || ''}`.trim();
      const mapUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(placeQuery)}`;
      const dirUrl = state.originName
        ? `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(state.originName)}&destination=${encodeURIComponent(placeQuery)}`
        : null;
      const distText = computeDistanceText(b);
      const distHtml =
        !state.originCoords && b.latitude != null && b.longitude != null
          ? `<button class="btn btn-outline btn-sm btn-row-origin" data-idx="${idx}" title="Use this place as starting point">Set Origin</button>`
          : escapeHtml(distText);
      const rawPhone = b.phone || (b.phone_numbers && b.phone_numbers[0]) || '';
      const singlePhone = rawPhone ? String(rawPhone).split(/[;,]/)[0].trim() : '';
      const phoneHtml = singlePhone
        ? `<a href="tel:${escapeHtml(singlePhone)}" title="Call to ask if open or book appointment">${escapeHtml(singlePhone)}</a>`
        : 'Not available';
      const websiteHtml = b.website
        ? `<a href="${escapeHtml(b.website)}" target="_blank">${escapeHtml(b.website)}</a>`
        : 'No Website';
      const mapHtml = `
        <button class="btn btn-outline btn-sm btn-show-map" data-idx="${idx}">Show Map</button>
        <a href="${escapeHtml(mapUrl)}" target="_blank">Google Maps</a>
        ${dirUrl ? ` · <a href="${escapeHtml(dirUrl)}" target="_blank">Directions</a>` : ''}
      `;

      return `
        <tr data-idx="${idx}">
          <td>${idx + 1}</td>
          <td>${escapeHtml(b.keyword || '-')}</td>
          <td>${escapeHtml(b.location || '-')}</td>
          <td title="${escapeHtml(b.company_name)}">${escapeHtml(b.company_name)}</td>
          <td>${escapeHtml(b.category || '-')}</td>
          <td>${websiteHtml}</td>
          <td>${phoneHtml}</td>
          <td>${escapeHtml(b.email || 'Not available')}</td>
          <td title="${escapeHtml(addr)}">${escapeHtml(addr)}</td>
          <td>${distHtml}</td>
          <td>${escapeHtml(formatRating(b))}</td>
          <td>${b.reviews_count != null ? b.reviews_count : 0}</td>
          <td title="${escapeHtml(b.hours_text || 'Not available')}">${escapeHtml(b.hours_text || 'Not available')}</td>
          <td>${mapHtml}</td>
        </tr>
      `;
    })
    .join('');

  el.tableBody.querySelectorAll('.btn-show-map').forEach(btn => {
    btn.addEventListener('click', () => {
      const place = rows[parseInt(btn.dataset.idx, 10)];
      if (place) showPlaceOnMap(place);
    });
  });

  el.tableBody.querySelectorAll('.btn-row-origin').forEach(btn => {
    btn.addEventListener('click', () => {
      const place = rows[parseInt(btn.dataset.idx, 10)];
      if (place && place.latitude != null && place.longitude != null) {
        state.originName = place.company_name || place.formatted_address || '';
        state.originCoords = { lat: place.latitude, lng: place.longitude };
        el.originInput.value = state.originName;
        renderTable();
      }
    });
  });
}

function haversineKm(lat1, lon1, lat2, lon2) {
  const toRad = d => (d * Math.PI) / 180;
  const R = 6371;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function computeDistanceText(place) {
  if (!state.originCoords || place.latitude == null || place.longitude == null) {
    return state.originName ? 'N/A' : 'Set origin';
  }
  const km = haversineKm(
    state.originCoords.lat,
    state.originCoords.lng,
    place.latitude,
    place.longitude
  );
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`;
}

async function setOrigin() {
  const q = el.originInput.value.trim();
  if (!q) {
    state.originName = '';
    state.originCoords = null;
    renderTable();
    return;
  }
  el.btnCalcDist.disabled = true;
  el.btnCalcDist.textContent = '...';
  try {
    const resp = await fetch(
      `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(q)}&format=jsonv2&limit=1`
    );
    const data = await resp.json();
    state.originName = q;
    if (data && data.length > 0) {
      state.originCoords = { lat: parseFloat(data[0].lat), lng: parseFloat(data[0].lon) };
    } else {
      state.originCoords = null;
    }
    renderTable();
  } catch (err) {
    console.error('Origin geocode failed:', err);
  } finally {
    el.btnCalcDist.disabled = false;
    el.btnCalcDist.textContent = 'Set Origin';
  }
}

function showPlaceOnMap(place) {
  const addr = place.formatted_address || place.address || place.location || '';
  const placeQuery = `${place.company_name || ''}, ${addr}`.replace(/^,\s*|,\s*$/g, '');
  const distText = computeDistanceText(place);

  el.mapTitle.textContent = place.company_name || 'Place Location';
  el.mapAddr.textContent =
    (state.originCoords && distText !== 'N/A' ? `${distText} from ${state.originName} · ` : '') +
    (addr || placeQuery);

  if (state.originName) {
    el.mapLink.href = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(state.originName)}&destination=${encodeURIComponent(placeQuery)}`;
    el.mapLink.textContent = 'Directions in Google Maps';
    el.mapFrame.src = `https://maps.google.com/maps?saddr=${encodeURIComponent(state.originName)}&daddr=${encodeURIComponent(placeQuery)}&output=embed`;
  } else {
    el.mapLink.href = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(placeQuery)}`;
    el.mapLink.textContent = 'Open in Google Maps';
    el.mapFrame.src = `https://maps.google.com/maps?q=${encodeURIComponent(placeQuery)}&z=15&output=embed`;
  }
  el.mapPanel.classList.remove('hidden');
}

function showWholeAreaMap() {
  const kw = state.keywords[0] || (state.businesses[0] && state.businesses[0].keyword) || 'places';
  const loc = state.locations[0] || (state.businesses[0] && state.businesses[0].location) || 'India';
  const areaQuery = `${kw} in ${loc}`;
  el.mapTitle.textContent = `Whole Area: ${areaQuery}`;
  el.mapAddr.textContent = `${state.businesses.length} places extracted`;
  el.mapLink.href = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(areaQuery)}`;
  el.mapLink.textContent = 'Open Area in Google Maps';
  el.mapFrame.src = `https://maps.google.com/maps?q=${encodeURIComponent(areaQuery)}&z=12&output=embed`;
  el.mapPanel.classList.remove('hidden');
}

async function loadBusinesses() {
  if (!state.currentJobId) return;
  try {
    state.businesses = await apiJson(`/businesses/?job_id=${state.currentJobId}&limit=500`);
    renderTable();
  } catch (err) {
    console.error('Failed to load businesses:', err);
  }
}

const KNOWN_CATEGORIES = new Set([
  'restaurant', 'hospital', 'pre school', 'preschool', 'play school', 'school',
  'college', 'university', 'education', 'real estate', 'computer shop', 'hotel',
  'clinic', 'pharmacy', 'doctor', 'bank', 'atm', 'cafe', 'bakery', 'gym',
  'salon', 'spa', 'supermarket', 'mall', 'store', 'shop', 'office', 'park',
]);

function normalizeSearchPairs(keywords, locations) {
  if (keywords.length === 2) {
    const k0 = keywords[0].toLowerCase().trim();
    const k1 = keywords[1].toLowerCase().trim();
    const k0IsCat = KNOWN_CATEGORIES.has(k0);
    const k1IsCat = KNOWN_CATEGORIES.has(k1);
    if (!k0IsCat && k1IsCat) {
      return {
        keywords: [keywords[1]],
        locations: locations.map(loc => `${keywords[0]}, ${loc}`),
      };
    }
    if (k0IsCat && !k1IsCat) {
      return {
        keywords: [keywords[0]],
        locations: locations.map(loc => `${keywords[1]}, ${loc}`),
      };
    }
  }
  return { keywords, locations };
}

async function startExtracting() {
  if (state.keywords.length === 0 && el.kwInput.value.trim()) addKeyword();
  if (state.locations.length === 0 && el.locInput.value.trim()) addLocation();

  if (state.keywords.length === 0 || state.locations.length === 0) {
    alert('Please add at least one keyword and one location.');
    return;
  }

  const ok = await checkHealth();
  if (!ok) {
    alert('Backend is offline. Please start the uvicorn server first.');
    return;
  }

  el.btnStart.disabled = true;
  el.btnStart.textContent = 'Extracting...';
  el.statusText.textContent = 'Running';

  try {
    const normalized = normalizeSearchPairs(state.keywords, state.locations);

    // Use Fast Places & Map API when Fast Mode is on for a single area search
    if (el.optFast.checked && normalized.keywords.length === 1 && normalized.locations.length === 1) {
      const kw = normalized.keywords[0];
      const loc = normalized.locations[0];
      el.processBanner.textContent = `Process: Started (Fast API) | Searching ${kw} in ${loc}...`;
      el.processBanner.classList.remove('hidden');
      el.substatus.textContent = `Fast searching ${kw} in ${loc}...`;

      const res = await apiJson(
        `/places/search?keyword=${encodeURIComponent(kw)}&location=${encodeURIComponent(loc)}&limit=100`
      );
      state.currentJobId = res.job_id;
      state.businesses = res.places || [];
      saveLocal();
      renderTable();

      el.processBanner.textContent =
        `Process: Ended (${res.cached ? 'cached' : 'completed'}) | Total: 1 | Done: 1 | Under Work: 0 | Saved: ${res.total} (100%)`;
      el.statusText.textContent = 'Ready';
      el.substatus.textContent = `Finished (${res.total} places${res.cached ? ' from cache' : ''}).`;
      el.btnStart.disabled = false;
      el.btnStart.textContent = 'Start Extracting';
      return;
    }

    const job = await apiJson('/search-jobs/', {
      method: 'POST',
      body: JSON.stringify({
        name: `Search ${new Date().toLocaleString()}`,
        keywords: normalized.keywords,
        locations: normalized.locations,
        settings: {
          fast_mode: el.optFast.checked,
          extract_email: el.optEmail.checked,
          extract_phone: el.optPhone.checked,
          extract_lat_lng: el.optLatlng.checked,
          delay_between_requests: parseFloat(el.optDelay.value) || 1,
          max_websites_per_job: parseInt(el.optMax.value, 10) || 100,
        },
      }),
    });

    state.currentJobId = job.id;
    saveLocal();
    await apiJson(`/search-jobs/${job.id}/start`, { method: 'POST' });

    el.processBanner.textContent = 'Process: Started (Under Work) | Total: 1 | Done: 0 | Under Work: 1 | Saved: 0 (0%)';
    el.processBanner.classList.remove('hidden');

    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(async () => {
      try {
        const p = await apiJson(`/search-jobs/${job.id}/progress`);
        const total = p.total || 0;
        const done = p.completed || 0;
        const underWork = p.status === 'running' ? Math.max(0, total - done) : 0;
        const pct = Math.round(p.progress || 0);

        if (p.status === 'running' || p.status === 'pending') {
          el.processBanner.textContent =
            `Process: Started (Under Work) | Total: ${total} | Done: ${done} | Under Work: ${underWork} | Saved: ${p.total_results || 0} (${pct}%)`;
          el.substatus.textContent = `Searching ${p.current_keyword || ''} in ${p.current_location || ''}...`;
        } else {
          el.processBanner.textContent =
            `Process: Ended (${p.status}) | Total: ${total} | Done: ${done} | Under Work: 0 | Saved: ${p.total_results || 0} (100%)`;
          el.statusText.textContent = 'Ready';
          el.substatus.textContent = `Finished (${p.total_results || 0} places found).`;
          el.btnStart.disabled = false;
          el.btnStart.textContent = 'Start Extracting';
          clearInterval(state.pollTimer);
          state.pollTimer = null;
        }

        await loadBusinesses();
      } catch (e) {
        console.error('Poll error:', e);
      }
    }, 2000);
  } catch (err) {
    alert(`Failed to start: ${err.message}`);
    el.btnStart.disabled = false;
    el.btnStart.textContent = 'Start Extracting';
  }
}

async function downloadFile(format) {
  if (!state.currentJobId) return;
  try {
    const resp = await fetch(`${API_BASE_URL}/exports/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        format,
        job_id: state.currentJobId,
        include_verified_only: false,
        include_unverified: true,
      }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = new Blob([await resp.arrayBuffer()], {
      type: resp.headers.get('content-type') || 'application/octet-stream',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `business_export_${Date.now()}.${format === 'excel' ? 'xlsx' : format}`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    alert(`Download failed: ${err.message}`);
  }
}

function init() {
  initElements();
  checkHealth();

  el.btnAddKw.addEventListener('click', () => addKeyword());
  el.kwInput.addEventListener('keypress', e => { if (e.key === 'Enter') addKeyword(); });
  el.btnAddLoc.addEventListener('click', () => addLocation());
  el.locInput.addEventListener('keypress', e => { if (e.key === 'Enter') addLocation(); });

  document.querySelectorAll('[data-kw]').forEach(b => b.addEventListener('click', () => addKeyword(b.dataset.kw)));
  document.querySelectorAll('[data-loc]').forEach(b => b.addEventListener('click', () => addLocation(b.dataset.loc)));

  el.btnStart.addEventListener('click', startExtracting);
  el.btnCsv.addEventListener('click', () => downloadFile('csv'));
  el.btnExcel.addEventListener('click', () => downloadFile('excel'));
  el.btnClear.addEventListener('click', () => {
    state.businesses = [];
    renderTable();
  });
  el.tableFilter.addEventListener('input', renderTable);
  el.btnCalcDist.addEventListener('click', setOrigin);
  el.originInput.addEventListener('keypress', e => { if (e.key === 'Enter') setOrigin(); });
  el.btnCloseMap.addEventListener('click', () => {
    el.mapPanel.classList.add('hidden');
  });
  el.btnFullMap.addEventListener('click', showWholeAreaMap);
  el.btnRefs.addEventListener('click', () => el.refsModal.classList.remove('hidden'));
  el.btnCloseRefs.addEventListener('click', () => el.refsModal.classList.add('hidden'));
  el.refsModal.addEventListener('click', e => {
    if (e.target === el.refsModal) el.refsModal.classList.add('hidden');
  });

  chrome.storage.local.get(['bra_keywords', 'bra_locations', 'bra_last_job_id'], data => {
    state.keywords = data.bra_keywords || [];
    state.locations = data.bra_locations || [];
    state.currentJobId = data.bra_last_job_id || null;
    renderTags();
    if (state.currentJobId) loadBusinesses();
  });
}

document.addEventListener('DOMContentLoaded', init);
