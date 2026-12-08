/**
 * Business Research Assistant - Side Panel Logic
 */

const API_BASE_URL = 'https://wtw-project.onrender.com/api/v1';

document.addEventListener('DOMContentLoaded', async () => {
  setupEventListeners();
  await refreshDashboard();
  checkHealth();
});

function setupEventListeners() {
  document.getElementById('btn-refresh').addEventListener('click', refreshDashboard);
  document.getElementById('btn-open-popup').addEventListener('click', () => {
    // Chrome doesn't directly support opening popup from sidepanel via API,
    // but the icon in toolbar is always clickable
  });
  document.getElementById('btn-open-options').addEventListener('click', () => {
    chrome.runtime.openOptionsPage();
  });
  document.getElementById('btn-retry-connection').addEventListener('click', checkHealth);

  // Action cards
  document.getElementById('action-new-search').addEventListener('click', () => {
    // Switch to search tab logic
  });
}

async function refreshDashboard() {
  try {
    const response = await fetch(`${API_BASE_URL}/dashboard/stats`);
    const stats = await response.json();

    document.getElementById('stat-total-businesses').textContent = stats.total_businesses;
    document.getElementById('stat-verified-businesses').textContent = stats.verified_businesses;
    document.getElementById('stat-total-jobs').textContent = stats.total_jobs;
    document.getElementById('stat-active-jobs').textContent = stats.active_jobs;

    // Refresh jobs list
    await refreshJobsList();
  } catch (error) {
    console.error('Failed to refresh dashboard:', error);
  }
}

async function refreshJobsList() {
  const jobsList = document.getElementById('recent-jobs');
  try {
    const response = await fetch(`${API_BASE_URL}/search-jobs/?limit=5`);
    const jobs = await response.json();

    if (jobs.length === 0) {
      jobsList.innerHTML = '<div class="empty-state">No recent jobs</div>';
      return;
    }

    jobsList.innerHTML = jobs.map(job => `
      <div class="job-item">
        <div class="job-name">${job.name}</div>
        <div class="job-meta">${job.status} - ${job.total_results} results</div>
      </div>
    `).join('');
  } catch (error) {
    jobsList.innerHTML = '<div class="empty-state">Failed to load jobs</div>';
  }
}

async function checkHealth() {
  const bar = document.getElementById('connection-bar');
  const backendStatus = document.getElementById('health-backend');

  try {
    const response = await fetch(`${API_BASE_URL}/health`);
    if (response.ok) {
      bar.className = 'connection-bar connected';
      backendStatus.textContent = 'Operational';
    } else {
      throw new Error();
    }
  } catch {
    bar.className = 'connection-bar error';
    backendStatus.textContent = 'Offline';
  }
}
