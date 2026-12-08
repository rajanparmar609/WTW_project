/**
 * Business Research Assistant - Popup Script
 * Handles the Chrome Extension popup UI and communication with backend API
 */

// Configuration
const API_BASE_URL = 'https://wtw-project.onrender.com/api/v1';
const STORAGE_KEYS = {
  KEYWORDS: 'bra_keywords',
  LOCATIONS: 'bra_locations',
  SETTINGS: 'bra_settings',
  LAST_JOB_ID: 'bra_last_job_id',
};

// State
let state = {
  keywords: [],
  locations: [],
  settings: {
    fastMode: false,
    extractEmail: true,
    extractPhone: true,
    extractLatLng: true,
    duplicateDetection: true,
    delay: 2,
    maxWebsites: 50,
    timeout: 30,
    concurrent: 3,
  },
  currentJobId: null,
  jobs: [],
  businesses: [],
  connectionStatus: 'disconnected',
};

// DOM Elements
const elements = {};

// Initialize DOM references
function initElements() {
  elements.connectionStatus = document.getElementById('connection-status');
  elements.statusText = elements.connectionStatus.querySelector('.status-text');

  // Tab elements
  elements.tabButtons = document.querySelectorAll('.tab-btn');
  elements.tabContents = document.querySelectorAll('.tab-content');

  // Search tab
  elements.keywordInput = document.getElementById('keyword-input');
  elements.locationInput = document.getElementById('location-input');
  elements.keywordTags = document.getElementById('keyword-tags');
  elements.locationTags = document.getElementById('location-tags');
  elements.btnAddKeyword = document.getElementById('btn-add-keyword');
  elements.btnAddLocation = document.getElementById('btn-add-location');
  elements.btnStartSearch = document.getElementById('btn-start-search');
  elements.searchCombinations = document.getElementById('search-combinations');

  // Settings
  elements.settingFastMode = document.getElementById('setting-fast-mode');
  elements.settingExtractEmail = document.getElementById('setting-extract-email');
  elements.settingExtractPhone = document.getElementById('setting-extract-phone');
  elements.settingExtractLatLng = document.getElementById('setting-extract-latlng');
  elements.settingDuplicateDetection = document.getElementById('setting-duplicate-detection');
  elements.settingDelay = document.getElementById('setting-delay');
  elements.settingMaxWebsites = document.getElementById('setting-max-websites');
  elements.settingTimeout = document.getElementById('setting-timeout');
  elements.settingConcurrent = document.getElementById('setting-concurrent');

  // Results tab
  elements.statTotal = document.getElementById('stat-total');
  elements.statVerified = document.getElementById('stat-verified');
  elements.statExportable = document.getElementById('stat-exportable');
  elements.resultsStatus = document.getElementById('results-status');
  elements.resultsList = document.getElementById('results-list');
  elements.btnExportCsv = document.getElementById('btn-export-csv');
  elements.btnExportExcel = document.getElementById('btn-export-excel');
  elements.btnExportJson = document.getElementById('btn-export-json');

  // Quick buttons
  elements.quickKeywords = document.querySelectorAll('[data-keyword]');
  elements.quickLocations = document.querySelectorAll('[data-location]');

  // Header buttons
  elements.btnFullApp = document.getElementById('btn-full-app');
  elements.btnSidepanel = document.getElementById('btn-sidepanel');
  elements.btnOptions = document.getElementById('btn-options');
}

// API Client
class ApiClient {
  static async request(endpoint, options = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    };

    try {
      const response = await fetch(url, config);
      const text = await response.text();
      let data = null;
      try {
        data = text ? JSON.parse(text) : {};
      } catch {
        data = { detail: text };
      }

      if (!response.ok) {
        throw new Error(data.detail || `HTTP ${response.status}`);
      }

      return data;
    } catch (error) {
      console.error(`API Error (${endpoint}):`, error);
      throw error;
    }
  }

  static async get(endpoint) {
    return this.request(endpoint, { method: 'GET' });
  }

  static async post(endpoint, data) {
    return this.request(endpoint, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  static async put(endpoint, data) {
    return this.request(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  static async delete(endpoint) {
    return this.request(endpoint, { method: 'DELETE' });
  }

  // Search Jobs
  static createJob(data) {
    return this.post('/search-jobs/', data);
  }

  static listJobs(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/search-jobs/?${query}`);
  }

  static getJob(jobId) {
    return this.get(`/search-jobs/${jobId}`);
  }

  static getProgress(jobId) {
    return this.get(`/search-jobs/${jobId}/progress`);
  }

  static getLogs(jobId, params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/search-jobs/${jobId}/logs?${query}`);
  }

  static startJob(jobId) {
    return this.post(`/search-jobs/${jobId}/start`);
  }

  static pauseJob(jobId) {
    return this.post(`/search-jobs/${jobId}/pause`);
  }

  static resumeJob(jobId) {
    return this.post(`/search-jobs/${jobId}/resume`);
  }

  static stopJob(jobId) {
    return this.post(`/search-jobs/${jobId}/stop`);
  }

  static deleteJob(jobId) {
    return this.delete(`/search-jobs/${jobId}`);
  }

  // Businesses
  static listBusinesses(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/businesses/?${query}`);
  }

  static getBusiness(businessId) {
    return this.get(`/businesses/${businessId}`);
  }

  static updateBusiness(businessId, data) {
    return this.put(`/businesses/${businessId}`, data);
  }

  static deleteBusiness(businessId) {
    return this.delete(`/businesses/${businessId}`);
  }

  static bulkDeleteBusinesses(ids) {
    return this.post('/businesses/bulk-delete', { ids });
  }

  static getStats(jobId) {
    return this.get(`/businesses/stats${jobId ? `?job_id=${jobId}` : ''}`);
  }

  // Exports
  static previewExport(data) {
    return this.post('/exports/preview', data);
  }

  static async downloadExport(data) {
    const response = await fetch(`${API_BASE_URL}/exports/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!response.ok) {
      const text = await response.text();
      let detail = text;
      try {
        detail = JSON.parse(text).detail || text;
      } catch {}
      throw new Error(detail || `HTTP ${response.status}`);
    }
    return response;
  }

  static getExportCount(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/exports/count?${query}`);
  }

  static getExportFields() {
    return this.get('/exports/fields');
  }

  // Dashboard
  static getDashboardStats() {
    return this.get('/dashboard/stats');
  }

  static getRecentJobs(limit = 10) {
    return this.get(`/dashboard/recent-jobs?limit=${limit}`);
  }

  static getJobHistory(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/dashboard/job-history?${query}`);
  }

  static getNotifications(limit = 20) {
    return this.get(`/dashboard/notifications?limit=${limit}`);
  }

  static getSystemHealth() {
    return this.get('/dashboard/system-health');
  }
}

// Storage Helpers
const Storage = {
  async get(keys) {
    return new Promise((resolve) => {
      chrome.storage.local.get(keys, resolve);
    });
  },

  async set(items) {
    return new Promise((resolve) => {
      chrome.storage.local.set(items, resolve);
    });
  },

  async remove(keys) {
    return new Promise((resolve) => {
      chrome.storage.local.remove(keys, resolve);
    });
  },
};

// Utility Functions
function showNotification(message, type = 'info') {
  // Create notification element
  const notification = document.createElement('div');
  notification.className = `notification notification-${type}`;
  notification.textContent = message;
  notification.style.cssText = `
    position: fixed;
    top: 10px;
    right: 10px;
    padding: 12px 16px;
    border-radius: 6px;
    color: white;
    font-size: 12px;
    font-weight: 500;
    z-index: 10000;
    animation: slideIn 0.3s ease;
    max-width: 300px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
  `;

  const colors = {
    info: '#2563eb',
    success: '#10b981',
    warning: '#f59e0b',
    error: '#ef4444',
  };
  notification.style.background = colors[type] || colors.info;

  // Add animation style if not exists
  if (!document.getElementById('notification-styles')) {
    const style = document.createElement('style');
    style.id = 'notification-styles';
    style.textContent = `
      @keyframes slideIn {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
      }
      @keyframes slideOut {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
      }
    `;
    document.head.appendChild(style);
  }

  document.body.appendChild(notification);

  setTimeout(() => {
    notification.style.animation = 'slideOut 0.3s ease';
    setTimeout(() => notification.remove(), 300);
  }, 3000);
}

function formatDate(dateString) {
  if (!dateString) return '-';
  const date = new Date(dateString);
  return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function formatNumber(num) {
  if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
  if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
  return num.toString();
}

// Tag Management
function renderKeywordTags() {
  elements.keywordTags.innerHTML = state.keywords.map((keyword, index) => `
    <span class="tag">
      ${escapeHtml(keyword)}
      <button data-index="${index}" title="Remove">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="18" y1="6" x2="6" y2="18"></line>
          <line x1="6" y1="6" x2="18" y2="18"></line>
        </svg>
      </button>
    </span>
  `).join('');

  // Add click handlers
  elements.keywordTags.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const index = parseInt(btn.dataset.index);
      removeKeyword(index);
    });
  });
}

function renderLocationTags() {
  elements.locationTags.innerHTML = state.locations.map((location, index) => `
    <span class="tag">
      ${escapeHtml(location)}
      <button data-index="${index}" title="Remove">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="18" y1="6" x2="6" y2="18"></line>
          <line x1="6" y1="6" x2="18" y2="18"></line>
        </svg>
      </button>
    </span>
  `).join('');

  elements.locationTags.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const index = parseInt(btn.dataset.index);
      removeLocation(index);
    });
  });
}

function addKeyword() {
  const keyword = elements.keywordInput.value.trim();
  if (!keyword) return;

  if (!state.keywords.includes(keyword)) {
    state.keywords.push(keyword);
    elements.keywordInput.value = '';
    renderKeywordTags();
    saveSettings();
    updateStartButton();
  }
}

function removeKeyword(index) {
  state.keywords.splice(index, 1);
  renderKeywordTags();
  saveSettings();
  updateStartButton();
}

function addLocation() {
  const location = elements.locationInput.value.trim();
  if (!location) return;

  if (!state.locations.includes(location)) {
    state.locations.push(location);
    elements.locationInput.value = '';
    renderLocationTags();
    saveSettings();
    updateStartButton();
  }
}

function removeLocation(index) {
  state.locations.splice(index, 1);
  renderLocationTags();
  saveSettings();
  updateStartButton();
}

function updateStartButton() {
  const hasKeywords = state.keywords.length > 0;
  const hasLocations = state.locations.length > 0;
  const combinations = state.keywords.length * state.locations.length;

  elements.btnStartSearch.disabled = !(hasKeywords && hasLocations);
  elements.searchCombinations.textContent = `${combinations} combination${combinations !== 1 ? 's' : ''}`;
}

// Settings
function loadSettingsFromUI() {
  state.settings = {
    fastMode: elements.settingFastMode.checked,
    extractEmail: elements.settingExtractEmail.checked,
    extractPhone: elements.settingExtractPhone.checked,
    extractLatLng: elements.settingExtractLatLng.checked,
    duplicateDetection: elements.settingDuplicateDetection.checked,
    delay: parseFloat(elements.settingDelay.value) || 2,
    maxWebsites: parseInt(elements.settingMaxWebsites.value) || 50,
    timeout: parseInt(elements.settingTimeout.value) || 30,
    concurrent: parseInt(elements.settingConcurrent.value) || 3,
  };
}

function applySettingsToUI() {
  elements.settingFastMode.checked = state.settings.fastMode;
  elements.settingExtractEmail.checked = state.settings.extractEmail;
  elements.settingExtractPhone.checked = state.settings.extractPhone;
  elements.settingExtractLatLng.checked = state.settings.extractLatLng;
  elements.settingDuplicateDetection.checked = state.settings.duplicateDetection;
  elements.settingDelay.value = state.settings.delay;
  elements.settingMaxWebsites.value = state.settings.maxWebsites;
  elements.settingTimeout.value = state.settings.timeout;
  elements.settingConcurrent.value = state.settings.concurrent;
}

async function saveSettings() {
  await Storage.set({
    [STORAGE_KEYS.KEYWORDS]: state.keywords,
    [STORAGE_KEYS.LOCATIONS]: state.locations,
    [STORAGE_KEYS.SETTINGS]: state.settings,
  });
}

async function loadSettings() {
  const data = await Storage.get([
    STORAGE_KEYS.KEYWORDS,
    STORAGE_KEYS.LOCATIONS,
    STORAGE_KEYS.SETTINGS,
    STORAGE_KEYS.LAST_JOB_ID,
  ]);

  state.keywords = data[STORAGE_KEYS.KEYWORDS] || [];
  state.locations = data[STORAGE_KEYS.LOCATIONS] || [];
  state.settings = { ...state.settings, ...(data[STORAGE_KEYS.SETTINGS] || {}) };
  state.currentJobId = data[STORAGE_KEYS.LAST_JOB_ID] || null;

  renderKeywordTags();
  renderLocationTags();
  applySettingsToUI();
  updateStartButton();
}

// Connection Status
function updateConnectionStatus(status, message) {
  state.connectionStatus = status;
  elements.connectionStatus.className = `connection-status ${status}`;
  elements.statusText.textContent = message;
}

async function checkBackendConnection() {
  updateConnectionStatus('connecting', 'Connecting to backend...');

  try {
    const health = await ApiClient.get('/health');
    updateConnectionStatus('connected', 'Connected to backend');
    return true;
  } catch (error) {
    updateConnectionStatus('error', 'Backend not running. Start the server first.');
    return false;
  }
}

// Tab Management
function switchTab(tabName) {
  elements.tabButtons.forEach(btn => {
    btn.classList.toggle('active', btn.dataset.tab === tabName);
  });
  elements.tabContents.forEach(content => {
    content.classList.toggle('active', content.id === `tab-${tabName}`);
  });

  // Load data when switching tabs
  if (tabName === 'results') {
    loadResultsSummary();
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

// Search Job Operations
async function startSearch() {
  loadSettingsFromUI();

  if (state.keywords.length === 0 || state.locations.length === 0) {
    showNotification('Please add at least one keyword and one location', 'warning');
    return;
  }

  const connected = await checkBackendConnection();
  if (!connected) return;

  try {
    elements.btnStartSearch.disabled = true;
    elements.btnStartSearch.querySelector('.btn-text').textContent = 'Starting...';
    elements.btnStartSearch.querySelector('.btn-loader').classList.remove('hidden');

    const normalized = normalizeSearchPairs(state.keywords, state.locations);
    const jobData = {
      name: `Search ${new Date().toLocaleString()}`,
      keywords: normalized.keywords,
      locations: normalized.locations,
      settings: state.settings,
    };

    const job = await ApiClient.createJob(jobData);
    state.currentJobId = job.id;
    await Storage.set({ [STORAGE_KEYS.LAST_JOB_ID]: job.id });

    // Start the job
    await ApiClient.startJob(job.id);

    showNotification('Search started!', 'success');
    switchTab('results');
    if (elements.resultsStatus) {
      elements.resultsStatus.textContent = 'Process: Started | Total: 1 | Done: 0 | Under Work: 1 | Saved: 0 (0%)';
      elements.resultsStatus.classList.remove('hidden');
    }

    // Start polling for progress
    startProgressPolling(job.id);
  } catch (error) {
    showNotification(`Failed to start search: ${error.message}`, 'error');
  } finally {
    elements.btnStartSearch.disabled = false;
    elements.btnStartSearch.querySelector('.btn-text').textContent = 'Start Search';
    elements.btnStartSearch.querySelector('.btn-loader').classList.add('hidden');
  }
}

let progressPollingInterval = null;

function startProgressPolling(jobId) {
  if (progressPollingInterval) {
    clearInterval(progressPollingInterval);
  }

  progressPollingInterval = setInterval(async () => {
    try {
      const progress = await ApiClient.getProgress(jobId);

      if (elements.resultsStatus) {
        const total = progress.total || 0;
        const done = progress.completed || 0;
        const underWork = progress.status === 'running' ? Math.max(0, total - done) : 0;
        const pct = Math.round(progress.progress || 0);

        if (progress.status === 'running' || progress.status === 'pending') {
          elements.resultsStatus.textContent =
            `Process: Started (Under Work) | Total: ${total} | Done: ${done} | Under Work: ${underWork} | Saved: ${progress.total_results || 0} (${pct}%)`;
        } else {
          const label = progress.status.charAt(0).toUpperCase() + progress.status.slice(1);
          elements.resultsStatus.textContent =
            `Process: Ended (${label}) | Total: ${total} | Done: ${done} | Under Work: 0 | Saved: ${progress.total_results || 0} (100%)`;
        }
        elements.resultsStatus.classList.remove('hidden');
      }

      loadResultsSummary();

      if (progress.status === 'completed' || progress.status === 'failed' || progress.status === 'stopped') {
        clearInterval(progressPollingInterval);
        progressPollingInterval = null;
      }
    } catch (error) {
      console.error('Progress polling error:', error);
    }
  }, 2000);
}

function stopProgressPolling() {
  if (progressPollingInterval) {
    clearInterval(progressPollingInterval);
    progressPollingInterval = null;
  }
}

async function loadJobs() {
  elements.jobsList.innerHTML = '<div class="empty-state">Loading jobs...</div>';

  try {
    const jobs = await ApiClient.listJobs({ limit: 20 });
    state.jobs = jobs;
    renderJobsList();
  } catch (error) {
    elements.jobsList.innerHTML = `<div class="empty-state">Failed to load jobs: ${error.message}</div>`;
  }
}

function renderJobsList() {
  if (state.jobs.length === 0) {
    elements.jobsList.innerHTML = '<div class="empty-state">No search jobs yet. Create one in the Search tab.</div>';
    return;
  }

  elements.jobsList.innerHTML = state.jobs.map(job => `
    <div class="job-item" data-job-id="${job.id}">
      <div class="job-header">
        <span class="job-name">${escapeHtml(job.name)}</span>
        <span class="job-status ${job.status}">${job.status}</span>
      </div>
      <div class="job-meta">
        <span>${job.keywords.length} keywords × ${job.locations.length} locations</span>
        <span>${job.total_results} results</span>
        <span>${job.verified_results} verified</span>
        <span>${formatDate(job.created_at)}</span>
      </div>
      <div class="job-progress">
        <div class="job-progress-bar" style="width: ${job.progress}%"></div>
      </div>
      <div class="job-actions">
        ${getJobActions(job)}
      </div>
    </div>
  `).join('');

  // Add event listeners
  elements.jobsList.querySelectorAll('.job-item').forEach(item => {
    const jobId = parseInt(item.dataset.jobId);
    const job = state.jobs.find(j => j.id === jobId);

    item.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        const action = btn.dataset.action;

        switch (action) {
          case 'pause':
            await pauseJob(jobId);
            break;
          case 'resume':
            await resumeJob(jobId);
            break;
          case 'stop':
            await stopJob(jobId);
            break;
          case 'view':
            await viewJobResults(jobId);
            break;
          case 'delete':
            if (confirm('Delete this job and all its data?')) {
              await deleteJob(jobId);
            }
            break;
        }
      });
    });
  });
}

function getJobActions(job) {
  const actions = [];

  if (job.status === 'running') {
    actions.push(`<button class="btn btn-secondary btn-sm" data-action="pause">Pause</button>`);
    actions.push(`<button class="btn btn-danger btn-sm" data-action="stop">Stop</button>`);
  } else if (job.status === 'paused') {
    actions.push(`<button class="btn btn-primary btn-sm" data-action="resume">Resume</button>`);
    actions.push(`<button class="btn btn-danger btn-sm" data-action="stop">Stop</button>`);
  } else if (job.status === 'pending') {
    actions.push(`<button class="btn btn-primary btn-sm" data-action="start">Start</button>`);
    actions.push(`<button class="btn btn-danger btn-sm" data-action="delete">Delete</button>`);
  } else {
    actions.push(`<button class="btn btn-secondary btn-sm" data-action="view">View Results</button>`);
    actions.push(`<button class="btn btn-danger btn-sm" data-action="delete">Delete</button>`);
  }

  return actions.join('');
}

function updateJobInList(progress) {
  const jobItem = elements.jobsList.querySelector(`[data-job-id="${progress.job_id}"]`);
  if (!jobItem) return;

  const statusEl = jobItem.querySelector('.job-status');
  const progressBar = jobItem.querySelector('.job-progress-bar');
  const metaEl = jobItem.querySelector('.job-meta');

  if (statusEl) {
    statusEl.className = `job-status ${progress.status}`;
    statusEl.textContent = progress.status;
  }

  if (progressBar) {
    progressBar.style.width = `${progress.progress}%`;
  }

  if (metaEl) {
    metaEl.innerHTML = `
      <span>${progress.current_keyword || '-'} / ${progress.current_location || '-'}</span>
      <span>${progress.total_results} results</span>
      <span>${progress.verified_results} verified</span>
    `;
  }

  // Update actions based on status
  const actionsEl = jobItem.querySelector('.job-actions');
  if (actionsEl) {
    const job = state.jobs.find(j => j.id === progress.job_id);
    if (job) {
      job.status = progress.status;
      job.progress = progress.progress;
      job.total_results = progress.total_results;
      job.verified_results = progress.verified_results;
      actionsEl.innerHTML = getJobActions(job);
      // Re-attach listeners
      actionsEl.querySelectorAll('button').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          e.stopPropagation();
          const action = btn.dataset.action;
          switch (action) {
            case 'pause': await pauseJob(progress.job_id); break;
            case 'resume': await resumeJob(progress.job_id); break;
            case 'stop': await stopJob(progress.job_id); break;
            case 'view': await viewJobResults(progress.job_id); break;
            case 'delete': if (confirm('Delete this job and all its data?')) await deleteJob(progress.job_id); break;
          }
        });
      });
    }
  }
}

async function pauseJob(jobId) {
  try {
    await ApiClient.pauseJob(jobId);
    showNotification('Job paused', 'info');
    loadJobs();
  } catch (error) {
    showNotification(`Failed to pause: ${error.message}`, 'error');
  }
}

async function resumeJob(jobId) {
  try {
    await ApiClient.resumeJob(jobId);
    showNotification('Job resumed', 'success');
    loadJobs();
    startProgressPolling(jobId);
  } catch (error) {
    showNotification(`Failed to resume: ${error.message}`, 'error');
  }
}

async function stopJob(jobId) {
  try {
    await ApiClient.stopJob(jobId);
    showNotification('Job stopped', 'info');
    loadJobs();
  } catch (error) {
    showNotification(`Failed to stop: ${error.message}`, 'error');
  }
}

async function deleteJob(jobId) {
  try {
    await ApiClient.deleteJob(jobId);
    showNotification('Job deleted', 'success');
    loadJobs();
  } catch (error) {
    showNotification(`Failed to delete: ${error.message}`, 'error');
  }
}

async function viewJobResults(jobId) {
  state.currentJobId = jobId;
  await Storage.set({ [STORAGE_KEYS.LAST_JOB_ID]: jobId });
  switchTab('results');
  loadResultsSummary();
}

// Results Summary
async function loadResultsSummary() {
  if (!state.currentJobId) {
    elements.statTotal.textContent = '0';
    elements.statVerified.textContent = '0';
    elements.statExportable.textContent = '0';
    elements.btnExportCsv.disabled = true;
    elements.btnExportExcel.disabled = true;
    elements.btnExportJson.disabled = true;
    if (elements.resultsList) {
      elements.resultsList.innerHTML = '<div class="empty-state">Search a place in the Search tab to view results.</div>';
    }
    return;
  }

  try {
    const [stats, businesses] = await Promise.all([
      ApiClient.getStats(state.currentJobId),
      ApiClient.listBusinesses({ job_id: state.currentJobId, limit: 100 }),
    ]);

    elements.statTotal.textContent = formatNumber(stats.total);
    elements.statVerified.textContent = formatNumber(stats.verified);
    elements.statExportable.textContent = formatNumber(stats.total - (stats.by_verification?.unverified || 0));

    const hasExportable = stats.total > 0;
    elements.btnExportCsv.disabled = !hasExportable;
    elements.btnExportExcel.disabled = !hasExportable;
    elements.btnExportJson.disabled = !hasExportable;

    if (elements.resultsList) {
      if (!businesses || businesses.length === 0) {
        elements.resultsList.innerHTML = '<div class="empty-state">No places found for this search. Try a different keyword or location.</div>';
      } else {
        elements.resultsList.innerHTML = businesses.map(place => {
          const coords = (place.latitude != null && place.longitude != null)
            ? `${place.latitude.toFixed(5)}, ${place.longitude.toFixed(5)}`
            : null;
          const mapLink = place.source_url || (coords ? `https://www.google.com/maps?q=${place.latitude},${place.longitude}` : null);
          const ratingText = place.rating != null
            ? `★ ${place.rating} (${place.reviews_count || 0} reviews)`
            : place.verification_status === 'verified'
              ? '★★★★★ (Verified)'
              : place.verification_status === 'partial'
                ? '★★★☆☆ (Partial)'
                : '★☆☆☆☆ (Bad - Unverified)';
          const addressText = place.formatted_address || place.address || 'Not available';
          const rawPhone = place.phone || (place.phone_numbers && place.phone_numbers[0]) || '';
          const singlePhone = rawPhone ? String(rawPhone).split(/[;,]/)[0].trim() : '';
          const phoneHtml = singlePhone
            ? `<a href="tel:${escapeHtml(singlePhone)}" title="Call to ask if open or book appointment">${escapeHtml(singlePhone)}</a>`
            : 'Not available';
          return `
            <div class="result-card">
              <div class="result-card-header">
                <span class="result-card-title">${escapeHtml(place.company_name || 'Unnamed Place')}</span>
                <span class="result-card-rating">${escapeHtml(ratingText)}</span>
              </div>
              <div class="result-card-meta">
                <div><strong>Address:</strong> ${escapeHtml(addressText)}</div>
                <div><strong>Phone:</strong> ${phoneHtml}</div>
                <div><strong>Email:</strong> ${escapeHtml(place.email || 'Not available')}</div>
                <div><strong>Website:</strong> ${place.website ? `<a href="${escapeHtml(place.website)}" target="_blank">${escapeHtml(place.website)}</a>` : 'No Website'}</div>
                <div><strong>Hours:</strong> ${escapeHtml(place.hours_text || 'Not available')}</div>
                <div><strong>Reviews:</strong> ${place.reviews_count != null ? place.reviews_count : 0}</div>
                ${mapLink ? `<div><strong>Map:</strong> <a href="${escapeHtml(mapLink)}" target="_blank">Open in Google Maps</a>${coords ? ` (${coords})` : ''}</div>` : ''}
              </div>
            </div>
          `;
        }).join('');
      }
    }
  } catch (error) {
    console.error('Failed to load stats:', error);
    elements.statTotal.textContent = '0';
    elements.statVerified.textContent = '0';
    elements.statExportable.textContent = '0';
    if (elements.resultsList) {
      elements.resultsList.innerHTML = `<div class="empty-state">Failed to load results: ${escapeHtml(error.message)}</div>`;
    }
  }
}

// Export Functions
async function exportData(format) {
  if (!state.currentJobId) {
    showNotification('No job selected', 'warning');
    return;
  }

  try {
    showNotification(`Preparing ${format.toUpperCase()} export...`, 'info');

    const exportData = {
      format,
      job_id: state.currentJobId,
      include_verified_only: false,
      include_unverified: true,
    };

    const response = await ApiClient.downloadExport(exportData);

    // Create download
    const blob = new Blob([await response.arrayBuffer()], { type: response.headers.get('content-type') });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const ext = format === 'excel' ? 'xlsx' : format;
    a.download = `business_export_${Date.now()}.${ext}`;
    a.click();
    URL.revokeObjectURL(url);

    showNotification(`${format.toUpperCase()} exported successfully!`, 'success');
  } catch (error) {
    showNotification(`Export failed: ${error.message}`, 'error');
  }
}

// Event Listeners
function setupEventListeners() {
  // Tab switching
  elements.tabButtons.forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  // Keyword/Location inputs
  elements.btnAddKeyword.addEventListener('click', addKeyword);
  elements.keywordInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') addKeyword();
  });

  elements.btnAddLocation.addEventListener('click', addLocation);
  elements.locationInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') addLocation();
  });

  // Quick buttons
  elements.quickKeywords.forEach(btn => {
    btn.addEventListener('click', () => {
      elements.keywordInput.value = btn.dataset.keyword;
      addKeyword();
    });
  });

  elements.quickLocations.forEach(btn => {
    btn.addEventListener('click', () => {
      elements.locationInput.value = btn.dataset.location;
      addLocation();
    });
  });

  // Settings changes
  [elements.settingFastMode, elements.settingExtractEmail, elements.settingExtractPhone,
   elements.settingExtractLatLng, elements.settingDuplicateDetection].forEach(el => {
    el.addEventListener('change', () => {
      loadSettingsFromUI();
      saveSettings();
    });
  });

  [elements.settingDelay, elements.settingMaxWebsites, elements.settingTimeout, elements.settingConcurrent].forEach(el => {
    el.addEventListener('change', () => {
      loadSettingsFromUI();
      saveSettings();
    });
  });

  // Start search
  elements.btnStartSearch.addEventListener('click', startSearch);

  // Export buttons
  elements.btnExportCsv.addEventListener('click', () => exportData('csv'));
  elements.btnExportExcel.addEventListener('click', () => exportData('excel'));
  elements.btnExportJson.addEventListener('click', () => exportData('json'));

  // Header buttons
  if (elements.btnFullApp) {
    elements.btnFullApp.addEventListener('click', () => {
      chrome.tabs.create({ url: chrome.runtime.getURL('app.html') });
    });
  }

  elements.btnSidepanel.addEventListener('click', async () => {
    const currentWindow = await chrome.windows.getCurrent();
    await chrome.sidePanel.open({ windowId: currentWindow.id });
  });

  elements.btnOptions.addEventListener('click', () => {
    chrome.runtime.openOptionsPage();
  });

  // Settings tab inputs - update start button when keywords/locations change
  elements.keywordInput.addEventListener('input', updateStartButton);
  elements.locationInput.addEventListener('input', updateStartButton);
}

// Utility
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Initialize
async function init() {
  initElements();
  setupEventListeners();
  await loadSettings();
  await checkBackendConnection();

  // Check if there's a running search to poll
  if (state.currentJobId) {
    try {
      const job = await ApiClient.getJob(state.currentJobId);
      if (job.status === 'running' || job.status === 'paused') {
        startProgressPolling(state.currentJobId);
      } else {
        loadResultsSummary();
      }
    } catch (error) {
      console.error('Failed to check current job:', error);
    }
  }
}

// Start when DOM is ready
document.addEventListener('DOMContentLoaded', init);

// Cleanup on unload
window.addEventListener('beforeunload', () => {
  stopProgressPolling();
});