/* VolunteerConnect – Live Dashboard & Shift Vacancy Polling */

(function () {
    'use strict';

    let shiftStatusChart = null;
    let zoneSignupsChart = null;
    let attendanceChart = null;

    function setText(id, value) {
        const el = document.getElementById(id);
        if (el && value !== undefined && value !== null) {
            el.textContent = String(value);
        }
    }

    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text == null ? '' : String(text);
        return div.innerHTML;
    }

    function statusBadgeHtml(status, label) {
        const map = {
            OPEN: 'bg-success-subtle text-success border border-success-subtle',
            FULL: 'bg-warning-subtle text-warning-emphasis border border-warning-subtle',
            COMPLETED: 'bg-primary-subtle text-primary border border-primary-subtle',
            CANCELLED: 'bg-secondary-subtle text-secondary border border-secondary-subtle',
            CONFIRMED: 'bg-success-subtle text-success border border-success-subtle',
        };
        const cls = map[status] || 'bg-light text-dark';
        return `<span class="badge rounded-pill ${cls}">${escapeHtml(label)}</span>`;
    }

    function priorityBadgeHtml(priority, label) {
        const map = {
            URGENT: 'bg-danger text-white',
            IMPORTANT: 'bg-warning text-dark',
            INFO: 'bg-info-subtle text-info-emphasis',
        };
        const cls = map[priority] || 'bg-secondary text-white';
        return `<span class="badge rounded-pill ${cls}">${escapeHtml(label)}</span>`;
    }

    function setConnectionHealthy(isHealthy, timestampText) {
        const staleBanner = document.getElementById('live-stale-banner');
        const dot = document.getElementById('live-status-dot');
        const statusLabel = document.getElementById('live-connection-text');
        const lastUpdatedEl = document.getElementById('live-last-updated');

        if (isHealthy) {
            if (staleBanner) staleBanner.classList.add('d-none');
            if (dot) dot.classList.remove('stale');
            if (statusLabel) statusLabel.textContent = 'Live Sync Active';
            if (lastUpdatedEl && timestampText) lastUpdatedEl.textContent = timestampText;
        } else {
            if (staleBanner) staleBanner.classList.remove('d-none');
            if (dot) dot.classList.add('stale');
            if (statusLabel) statusLabel.textContent = 'Disconnected (Stale Data)';
        }
    }

    function initOrUpdateCharts(chartsData) {
        if (typeof window.Chart === 'undefined' || !chartsData) return;

        const shiftCanvas = document.getElementById('chart-shift-status');
        if (shiftCanvas) {
            const cfg = {
                labels: chartsData.shift_status.labels,
                datasets: [{
                    data: chartsData.shift_status.values,
                    backgroundColor: ['#10b981', '#f59e0b', '#3b82f6', '#94a3b8'],
                    borderWidth: 0,
                }],
            };
            if (shiftStatusChart) {
                shiftStatusChart.data = cfg;
                shiftStatusChart.update('none');
            } else {
                shiftStatusChart = new window.Chart(shiftCanvas, {
                    type: 'doughnut',
                    data: cfg,
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'bottom' } },
                    },
                });
            }
        }

        const zoneCanvas = document.getElementById('chart-zone-signups');
        if (zoneCanvas) {
            const cfg = {
                labels: chartsData.zone_signups.labels,
                datasets: [{
                    label: 'Confirmed Volunteers',
                    data: chartsData.zone_signups.values,
                    backgroundColor: ['#2563eb', '#7c3aed', '#10b981', '#4f46e5', '#0d9488'],
                    borderRadius: 8,
                }],
            };
            if (zoneSignupsChart) {
                zoneSignupsChart.data = cfg;
                zoneSignupsChart.update('none');
            } else {
                zoneSignupsChart = new window.Chart(zoneCanvas, {
                    type: 'bar',
                    data: cfg,
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { display: false } },
                        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
                    },
                });
            }
        }

        const attCanvas = document.getElementById('chart-attendance');
        if (attCanvas) {
            const cfg = {
                labels: chartsData.attendance.labels,
                datasets: [{
                    data: chartsData.attendance.values,
                    backgroundColor: ['#10b981', '#ef4444', '#6366f1'],
                    borderWidth: 0,
                }],
            };
            if (attendanceChart) {
                attendanceChart.data = cfg;
                attendanceChart.update('none');
            } else {
                attendanceChart = new window.Chart(attCanvas, {
                    type: 'pie',
                    data: cfg,
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'bottom' } },
                    },
                });
            }
        }
    }

    function updateDashboardDOM(data) {
        if (!data || !data.stats) return;
        const s = data.stats;

        setText('kpi-total-volunteers', s.total_volunteers);
        setText('kpi-total-events', s.total_events);
        setText('kpi-active-shifts', s.active_shifts);
        setText('kpi-available-vacancies', s.available_vacancies);
        setText('kpi-completed-shifts', s.completed_shifts);
        setText('kpi-attendance-rate', `${s.attendance_rate}%`);
        setText('kpi-attendance-detail', `${s.present_count} Present / ${s.absent_count} Absent`);

        const shiftsTbody = document.getElementById('live-upcoming-shifts-body');
        if (shiftsTbody && Array.isArray(data.upcoming_shifts)) {
            if (data.upcoming_shifts.length === 0) {
                shiftsTbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-3">No upcoming shifts scheduled.</td></tr>';
            } else {
                shiftsTbody.innerHTML = data.upcoming_shifts.map((sh) => `
                    <tr>
                        <td>
                            <div class="fw-semibold">${escapeHtml(sh.title)}</div>
                            <small class="text-muted">${escapeHtml(sh.event_title)}</small>
                        </td>
                        <td><span class="badge bg-light text-dark border">${escapeHtml(sh.zone_name)}</span></td>
                        <td>
                            <div>${escapeHtml(sh.date_display)}</div>
                            <small class="text-muted">${escapeHtml(sh.time_display)}</small>
                        </td>
                        <td>
                            <span class="fw-bold text-primary">${sh.vacancies}</span>
                            <small class="text-muted">/ ${sh.capacity} open</small>
                        </td>
                        <td>${statusBadgeHtml(sh.status, sh.status_display)}</td>
                    </tr>
                `).join('');
            }
        }

        const regTbody = document.getElementById('live-recent-registrations-body');
        if (regTbody && Array.isArray(data.recent_registrations)) {
            if (data.recent_registrations.length === 0) {
                regTbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-3">No recent registrations yet.</td></tr>';
            } else {
                regTbody.innerHTML = data.recent_registrations.map((r) => `
                    <tr>
                        <td>
                            <div class="fw-semibold">${escapeHtml(r.volunteer_name)}</div>
                            <small class="text-muted">@${escapeHtml(r.volunteer_username)}</small>
                        </td>
                        <td>
                            <div>${escapeHtml(r.shift_title)}</div>
                            <small class="text-muted">${escapeHtml(r.event_title)}</small>
                        </td>
                        <td>${statusBadgeHtml(r.status, r.status_display)}</td>
                        <td><small class="text-muted">${escapeHtml(r.timestamp)}</small></td>
                    </tr>
                `).join('');
            }
        }

        const annContainer = document.getElementById('live-announcements-list');
        if (annContainer && Array.isArray(data.recent_announcements)) {
            if (data.recent_announcements.length === 0) {
                annContainer.innerHTML = '<div class="text-muted small py-2">No active announcements.</div>';
            } else {
                annContainer.innerHTML = data.recent_announcements.map((a) => `
                    <div class="p-3 rounded-3 border bg-light-subtle mb-2">
                        <div class="d-flex justify-content-between align-items-center mb-1">
                            <span class="fw-semibold">${escapeHtml(a.title)}</span>
                            ${priorityBadgeHtml(a.priority, a.priority_display)}
                        </div>
                        <p class="small text-muted mb-1">${escapeHtml(a.message)}</p>
                        <small class="text-muted">By ${escapeHtml(a.created_by)} &middot; ${escapeHtml(a.created_at)}</small>
                    </div>
                `).join('');
            }
        }

        initOrUpdateCharts(data.charts);
        setConnectionHealthy(true, data.last_updated_display);
    }

    function pollDashboard(endpoint) {
        fetch(endpoint, { headers: { 'X-Requested-With': 'XMLHttpRequest' }, cache: 'no-store' })
            .then((response) => {
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }
                return response.json();
            })
            .then((data) => {
                updateDashboardDOM(data);
            })
            .catch(() => {
                setConnectionHealthy(false);
            });
    }

    function pollAvailableShifts(endpoint) {
        fetch(endpoint, { headers: { 'X-Requested-With': 'XMLHttpRequest' }, cache: 'no-store' })
            .then((response) => {
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }
                return response.json();
            })
            .then((data) => {
                if (data && Array.isArray(data.shifts)) {
                    data.shifts.forEach((sh) => {
                        setText(`shift-vacancies-${sh.id}`, `${sh.vacancies} of ${sh.capacity} spots left`);
                        setText(`shift-confirmed-${sh.id}`, `${sh.confirmed_count}/${sh.capacity} filled`);
                        const statusBox = document.getElementById(`shift-status-badge-${sh.id}`);
                        if (statusBox) {
                            statusBox.innerHTML = statusBadgeHtml(sh.status, sh.status_display);
                        }
                    });
                }
                setConnectionHealthy(true, data.last_updated_display);
            })
            .catch(() => {
                setConnectionHealthy(false);
            });
    }

    document.addEventListener('DOMContentLoaded', function () {
        if (window.VC_INITIAL_CHARTS) {
            initOrUpdateCharts(window.VC_INITIAL_CHARTS);
        }

        const dashboardEl = document.querySelector('[data-live-dashboard-url]');
        if (dashboardEl) {
            const url = dashboardEl.getAttribute('data-live-dashboard-url');
            const refreshBtn = document.getElementById('live-refresh-btn');
            if (refreshBtn) {
                refreshBtn.addEventListener('click', function () {
                    pollDashboard(url);
                });
            }
            pollDashboard(url);
            window.setInterval(function () {
                pollDashboard(url);
            }, 5000);
        }

        const shiftsEl = document.querySelector('[data-live-shifts-url]');
        if (shiftsEl) {
            const url = shiftsEl.getAttribute('data-live-shifts-url');
            const refreshBtn = document.getElementById('live-refresh-btn');
            if (refreshBtn) {
                refreshBtn.addEventListener('click', function () {
                    pollAvailableShifts(url);
                });
            }
            window.setInterval(function () {
                pollAvailableShifts(url);
            }, 5000);
        }
    });
})();
