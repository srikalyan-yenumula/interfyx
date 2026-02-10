/**
 * Main JavaScript file for Campus Interview Platform
 * Handles auth state, navigation, and common utilities
 */

// API Configuration
const API_BASE_URL = '/api';

// Auth State Management
const Auth = {
    getToken: () => localStorage.getItem('access_token'),
    setToken: (token) => localStorage.setItem('access_token', token),
    removeToken: () => localStorage.removeItem('access_token'),
    isAuthenticated: () => !!localStorage.getItem('access_token'),

    // Check auth and redirect if needed
    requireAuth: () => {
        if (!Auth.isAuthenticated()) {
            window.location.href = '/login';
        }
    },

    // Redirect to feed if already logged in
    redirectIfAuthenticated: () => {
        if (Auth.isAuthenticated()) {
            window.location.href = '/feed';
        }
    },

    // Handle logout
    logout: () => {
        Auth.removeToken();
        localStorage.removeItem('user_info');
        window.location.href = '/login';
    },

    // Get current user info from API
    fetchProfile: async () => {
        try {
            const response = await fetch(`${API_BASE_URL}/auth/me`, {
                headers: Auth.getHeaders()
            });
            if (response.ok) {
                const user = await response.json();
                localStorage.setItem('user_info', JSON.stringify(user));
                return user;
            } else {
                // Token might be invalid
                Auth.logout();
            }
        } catch (error) {
            console.error('Failed to fetch profile', error);
        }
        return null;
    },

    // Get headers with auth token
    getHeaders: (isJson = true) => {
        const headers = {};
        if (isJson) headers['Content-Type'] = 'application/json';

        const token = Auth.getToken();
        if (token) headers['Authorization'] = `Bearer ${token}`;

        return headers;
    },

    // Explore mode helpers (allows unauthenticated users to preview 2 experiences)
    isExploreMode: () => sessionStorage.getItem('explore_mode') === 'true' && !Auth.isAuthenticated(),

    enterExploreMode: () => {
        sessionStorage.setItem('explore_mode', 'true');
        sessionStorage.setItem('explore_views', '0');
    },

    incrementExploreViews: () => {
        const count = parseInt(sessionStorage.getItem('explore_views') || '0', 10) + 1;
        sessionStorage.setItem('explore_views', count.toString());
        return count;
    },

    getExploreViews: () => parseInt(sessionStorage.getItem('explore_views') || '0', 10),

    exitExploreMode: () => {
        sessionStorage.removeItem('explore_mode');
        sessionStorage.removeItem('explore_views');
    },

    // Check auth, but also allow explore mode
    requireAuthOrExplore: () => {
        if (Auth.isAuthenticated()) return;
        if (Auth.isExploreMode()) return;
        window.location.href = '/login';
    },

    // Check if explore limit is reached (used before navigating to detail)
    canExploreMore: () => {
        if (Auth.isAuthenticated()) return true;
        if (!Auth.isExploreMode()) return false;
        return Auth.getExploreViews() < 2;
    }
};

// UI Utilities
const UI = {
    // Show toast notification. Optional onClick callback for clickable toasts.
    showToast: (message, type = 'info', onClick = null) => {
        const container = document.getElementById('toast-container');
        if (!container) return;

        const toast = document.createElement('div');

        // Colors based on type
        let bgClass, icon;
        switch (type) {
            case 'success':
                bgClass = 'bg-green-50 text-green-800 border-green-200';
                icon = '<svg class="w-5 h-5 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path></svg>';
                break;
            case 'error':
                bgClass = 'bg-red-50 text-red-800 border-red-200';
                icon = '<svg class="w-5 h-5 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>';
                break;
            default:
                bgClass = 'bg-blue-50 text-blue-800 border-blue-200';
                icon = '<svg class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>';
        }

        const cursorClass = onClick ? 'cursor-pointer hover:opacity-90' : '';
        toast.className = `flex items-center w-full max-w-sm p-4 mb-4 text-sm rounded-lg border shadow-sm toast-enter ${bgClass} ${cursorClass}`;
        toast.innerHTML = `
            <div class="inline-flex items-center justify-center flex-shrink-0 w-8 h-8 rounded-lg">
                ${icon}
            </div>
            <div class="ml-3 text-sm font-normal flex-1 toast-content">${message}</div>
            <button type="button" class="ml-auto -mx-1.5 -my-1.5 rounded-lg focus:ring-2 p-1.5 inline-flex h-8 w-8 hover:bg-gray-200 toast-close-btn" onclick="event.stopPropagation(); this.parentElement.remove()">
                <span class="sr-only">Close</span>
                <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
            </button>
        `;

        // Add click handler for the toast content area (not the close button)
        if (onClick) {
            toast.addEventListener('click', (e) => {
                // Don't trigger if clicking the close button
                if (!e.target.closest('.toast-close-btn')) {
                    toast.remove();
                    onClick();
                }
            });
        }

        container.appendChild(toast);

        // Auto remove after 5 seconds
        setTimeout(() => {
            if (toast.parentElement) toast.remove();
        }, 5000);
    },

    // Format date relative (e.g. "2 hours ago")
    formatDateRelative: (dateString) => {
        if (!dateString) return '';

        // Ensure UTC interpretation if no timezone offset is present
        let dateToParse = dateString;
        if (typeof dateString === 'string' && !dateString.includes('Z') && !dateString.includes('+')) {
            dateToParse = dateString + 'Z';
        }

        const date = new Date(dateToParse);
        const now = new Date(); // Browser's local time (correct for diffing with another instant)
        const seconds = Math.floor((now - date) / 1000);

        // Future dates or very recent
        if (seconds < 5) return "Just now";
        if (seconds < 60) return "Just now"; // User asked for "perfect time agos", usually < 1m is "Just now"

        const minutes = Math.floor(seconds / 60);
        if (minutes < 60) return `${minutes} minute${minutes !== 1 ? 's' : ''} ago`;

        const hours = Math.floor(minutes / 60);
        if (hours < 24) return `${hours} hour${hours !== 1 ? 's' : ''} ago`;

        const days = Math.floor(hours / 24);
        if (days < 7) return `${days} day${days !== 1 ? 's' : ''} ago`;

        // Fallback to absolute date in India Time for older items
        return UI.formatDate(dateString);
    },

    // Format boolean
    formatBool: (val) => val ? 'Yes' : 'No',

    // Format absolute date in India Time
    formatDate: (dateString) => {
        if (!dateString) return '';

        // Ensure UTC interpretation
        let dateToParse = dateString;
        if (typeof dateString === 'string' && !dateString.includes('Z') && !dateString.includes('+')) {
            dateToParse = dateString + 'Z';
        }

        const date = new Date(dateToParse);

        // Force India Standard Time
        return new Intl.DateTimeFormat('en-IN', {
            day: 'numeric',
            month: 'short',
            year: 'numeric',
            hour: 'numeric',
            minute: 'numeric',
            hour12: true,
            timeZone: 'Asia/Kolkata'
        }).format(date);
    },

    // Format time only (e.g. 10:30 AM) in India Time
    formatTime: (dateString) => {
        if (!dateString) return '';

        let dateToParse = dateString;
        if (typeof dateString === 'string' && !dateString.includes('Z') && !dateString.includes('+')) {
            dateToParse = dateString + 'Z';
        }

        const date = new Date(dateToParse);

        return new Intl.DateTimeFormat('en-IN', {
            hour: 'numeric',
            minute: 'numeric',
            hour12: true,
            timeZone: 'Asia/Kolkata'
        }).format(date);
    },

    // Update navbar based on auth state
    updateNav: () => {
        const authLinks = document.querySelectorAll('.auth-required');
        const guestLinks = document.querySelectorAll('.guest-only');
        const user = JSON.parse(localStorage.getItem('user_info') || '{}');

        if (Auth.isAuthenticated()) {
            authLinks.forEach(el => el.classList.remove('hidden'));
            guestLinks.forEach(el => el.classList.add('hidden'));

            // Update user info in nav
            const nameEl = document.getElementById('nav-user-name');
            if (nameEl && user.name) nameEl.textContent = user.name;

            // Show admin link if admin
            const adminLink = document.getElementById('nav-admin-link');
            const mobileAdminLink = document.getElementById('mobile-nav-admin-link');

            if (user.is_admin) {
                if (adminLink) adminLink.classList.remove('hidden');
                if (mobileAdminLink) mobileAdminLink.classList.remove('hidden');
            } else {
                if (adminLink) adminLink.classList.add('hidden');
                if (mobileAdminLink) mobileAdminLink.classList.add('hidden');
            }

            // Update profile link
            const profileLink = document.getElementById('nav-profile-link');
            const mobileProfileLink = document.getElementById('mobile-nav-profile-link');
            if (user.id) {
                if (profileLink) profileLink.href = `/profile/${user.id}`;
                if (mobileProfileLink) mobileProfileLink.href = `/profile/${user.id}`;
            }

        } else {
            authLinks.forEach(el => el.classList.add('hidden'));
            guestLinks.forEach(el => el.classList.remove('hidden'));
        }
    }
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    // Check if we need to refresh user profile
    if (Auth.isAuthenticated() && !localStorage.getItem('user_info')) {
        Auth.fetchProfile().then(() => UI.updateNav());
    } else {
        UI.updateNav();
    }

    // Handle logout button
    const logoutBtn = document.getElementById('btn-logout');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', (e) => {
            e.preventDefault();
            Auth.logout();
        });
    }

    const mobileLogoutBtn = document.getElementById('mobile-btn-logout');
    if (mobileLogoutBtn) {
        mobileLogoutBtn.addEventListener('click', (e) => {
            e.preventDefault();
            Auth.logout();
        });
    }

    // Handle Profile Dropdown
    const userMenuBtn = document.getElementById('user-menu-button');
    const userMenuDropdown = document.getElementById('user-menu-dropdown');

    if (userMenuBtn && userMenuDropdown) {
        userMenuBtn.setAttribute('aria-expanded', 'false');
        userMenuBtn.setAttribute('aria-haspopup', 'menu');
        // Toggle on click
        userMenuBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            userMenuDropdown.classList.toggle('hidden');
            userMenuBtn.setAttribute('aria-expanded', (!userMenuDropdown.classList.contains('hidden')).toString());
        });

        // Close when clicking outside
        document.addEventListener('click', (e) => {
            if (!userMenuBtn.contains(e.target) && !userMenuDropdown.contains(e.target)) {
                userMenuDropdown.classList.add('hidden');
                userMenuBtn.setAttribute('aria-expanded', 'false');
            }
        });
    }

    // Handle Mobile Profile Dropdown
    const mobileUserMenuBtn = document.getElementById('mobile-user-menu-button');
    const mobileUserMenuDropdown = document.getElementById('mobile-user-menu-dropdown');

    if (mobileUserMenuBtn && mobileUserMenuDropdown) {
        mobileUserMenuBtn.setAttribute('aria-expanded', 'false');
        mobileUserMenuBtn.setAttribute('aria-haspopup', 'menu');
        // Toggle on click
        mobileUserMenuBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            mobileUserMenuDropdown.classList.toggle('hidden');
            mobileUserMenuBtn.setAttribute('aria-expanded', (!mobileUserMenuDropdown.classList.contains('hidden')).toString());
        });

        // Close when clicking outside
        document.addEventListener('click', (e) => {
            if (!mobileUserMenuBtn.contains(e.target) && !mobileUserMenuDropdown.contains(e.target)) {
                mobileUserMenuDropdown.classList.add('hidden');
                mobileUserMenuBtn.setAttribute('aria-expanded', 'false');
            }
        });
    }
});
