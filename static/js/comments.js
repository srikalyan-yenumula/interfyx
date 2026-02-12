/**
 * YouTube-style Comment System Logic (Visual Refined)
 */

const CommentSystem = {
    experienceId: null,
    currentUser: null,
    comments: [],
    sortBy: 'newest', // 'newest' | 'top'
    openReplyId: null, // Track which reply box is open
    // We can keep expandedThreads for state, but visual is simpler now
    expandedThreads: new Set(),

    allowComments: true, // Default to true

    init(experienceId, currentUser, allowComments = true) {
        this.experienceId = experienceId;
        this.currentUser = currentUser || {};
        this.allowComments = allowComments;
        this.cacheDOM();
        this.bindEvents();
        this.fetchComments();
    },

    cacheDOM() {
        this.dom = {
            commentCount: document.getElementById('comment-count'),
            sortBtn: document.getElementById('comment-sort-btn'),
            sortMenu: document.getElementById('comment-sort-menu'),
            sortNewest: document.getElementById('sort-newest'),
            sortTop: document.getElementById('sort-top'),
            sortReplies: document.getElementById('sort-replies'),
            list: document.getElementById('comments-list'),
            mainInputWrapper: document.getElementById('main-comment-input-wrapper'),
            mainInput: document.getElementById('main-comment-input'),
            mainActions: document.getElementById('main-comment-actions'),
            cancelBtn: document.getElementById('main-comment-cancel'),
            submitBtn: document.getElementById('main-comment-submit'),
        };
        // Set initial label
        if (this.dom.sortBtn) {
            const label = this.dom.sortBtn.querySelector('span');
            if (label) label.textContent = 'Sort by Newest';
        }

        if (!this.allowComments) {
            // Hide header elements
            if (this.dom.commentCount) this.dom.commentCount.parentElement.classList.add('hidden'); // Hide the whole h3
            if (this.dom.sortBtn) this.dom.sortBtn.parentElement.classList.add('hidden'); // Hide sort container

            // Hide input
            if (this.dom.mainInputWrapper) {
                this.dom.mainInputWrapper.parentElement.parentElement.classList.add('hidden'); // Hide the entire input row (avatar + input)
            }

            // Show Disabled Message
            if (this.dom.list) {
                const msg = document.createElement('div');
                msg.className = 'text-center py-8 text-gray-500 italic';
                msg.textContent = 'Comments are turned off for this experience.';
                this.dom.list.parentNode.insertBefore(msg, this.dom.list);
            }
        }
    },

    bindEvents() {
        if (this.dom.sortBtn) {
            this.dom.sortBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.dom.sortMenu.classList.toggle('hidden');
            });
        }
        document.addEventListener('click', (e) => {
            if (this.dom.sortBtn && !this.dom.sortBtn.contains(e.target) && !this.dom.sortMenu.contains(e.target)) {
                this.dom.sortMenu.classList.add('hidden');
            }
        });
        if (this.dom.sortNewest) {
            this.dom.sortNewest.addEventListener('click', () => this.changeSort('newest'));
        }
        if (this.dom.sortTop) {
            this.dom.sortTop.addEventListener('click', () => this.changeSort('top'));
        }
        if (this.dom.sortReplies) {
            this.dom.sortReplies.addEventListener('click', () => this.changeSort('replies'));
        }
        if (this.dom.mainInput) {
            this.dom.mainInput.addEventListener('focus', () => {
                this.dom.mainActions.classList.remove('hidden');
                this.dom.mainInputWrapper.classList.add('border-black', 'dark:border-white');
                this.dom.mainInputWrapper.classList.remove('border-gray-300', 'dark:border-zinc-700');
            });
            this.dom.mainInput.addEventListener('input', (e) => {
                this.toggleSubmitButton(this.dom.submitBtn, e.target.value);
                this.autoResizeTextarea(e.target);
            });
        }
        if (this.dom.cancelBtn) {
            this.dom.cancelBtn.addEventListener('click', () => {
                this.dom.mainInput.value = '';
                this.dom.mainActions.classList.add('hidden');
                this.dom.mainInput.blur();
                this.dom.mainInput.style.height = 'auto';
                this.toggleSubmitButton(this.dom.submitBtn, '');
                this.dom.mainInputWrapper.classList.remove('border-black', 'dark:border-white');
                this.dom.mainInputWrapper.classList.add('border-gray-300', 'dark:border-zinc-700');
            });
        }
        if (this.dom.submitBtn) {
            this.dom.submitBtn.addEventListener('click', () => {
                const content = this.dom.mainInput.value.trim();
                if (content) {
                    this.postComment(content);
                }
            });
        }
    },

    changeSort(type) {
        this.sortBy = type;
        this.dom.sortMenu.classList.add('hidden');
        const opts = { 'newest': this.dom.sortNewest, 'top': this.dom.sortTop, 'replies': this.dom.sortReplies };
        Object.values(opts).forEach(el => {
            if (el) el.classList.remove('bg-gray-100', 'dark:bg-zinc-700', 'font-medium')
        });
        if (opts[type]) opts[type].classList.add('bg-gray-100', 'dark:bg-zinc-700', 'font-medium');

        // Update label
        const label = this.dom.sortBtn.querySelector('span');
        if (label) {
            // Simplified mapping
            const map = { 'newest': 'Newest', 'top': 'Most Likes', 'replies': 'Most Replies' };
            label.textContent = `Sort by ${map[type]}`;
        }

        this.renderComments();
    },

    toggleSubmitButton(btn, value) {
        if (value.trim().length > 0) {
            btn.removeAttribute('disabled');
            btn.classList.remove('opacity-50', 'cursor-not-allowed', 'bg-gray-100', 'bg-gray-200', 'text-gray-500', 'dark:bg-zinc-800', 'dark:text-gray-500');
            btn.classList.add('bg-blue-600', 'text-white', 'hover:bg-blue-700', 'dark:bg-blue-600');
        } else {
            btn.setAttribute('disabled', 'true');
            btn.classList.add('opacity-50', 'cursor-not-allowed', 'bg-gray-100', 'text-gray-500', 'dark:bg-zinc-800', 'dark:text-gray-500');
            btn.classList.remove('bg-blue-600', 'text-white', 'hover:bg-blue-700', 'dark:bg-blue-600');
        }
    },

    autoResizeTextarea(el) {
        el.style.height = 'auto';
        el.style.height = el.scrollHeight + 'px';
    },

    async fetchComments() {
        try {
            const response = await fetch(`/api/experiences/${this.experienceId}/comments`, {
                headers: Auth.getHeaders()
            });
            if (response.ok) {
                this.comments = await response.json();
                this.updateCount();
                this.renderComments();
            }
        } catch (error) {
            console.error('Failed to fetch comments', error);
        }
    },

    updateCount() {
        // Count total comments including replies
        let total = 0;
        const countNode = (c) => {
            total++;
            if (c.replies) c.replies.forEach(countNode);
        };
        this.comments.forEach(countNode);

        if (this.dom.commentCount) {
            this.dom.commentCount.textContent = `${total.toLocaleString()} Comments`;
        }
    },

    async postComment(content, parentId = null) {
        if (!Auth.isAuthenticated()) {
            Auth.redirectToLogin();
            return;
        }

        const tempId = 'temp-' + Date.now();
        const newComment = {
            id: tempId,
            content: content,
            author_name: this.currentUser?.name || 'User',
            created_at: new Date().toISOString(),
            parent_id: parentId,
            replies: [],
            // Optimistic UI defaults
            upvote_count: 0,
            user_has_upvoted: false
        };
        try {
            if (!parentId) {
                this.comments.unshift(newComment);
                this.dom.cancelBtn.click();
                this.renderComments();
            } else {
                // Determine parent recursively
                const findAndInsert = (list) => {
                    for (let c of list) {
                        if (c.id === parentId) {
                            if (!c.replies) c.replies = [];
                            c.replies.push(newComment);
                            return true;
                        }
                        if (c.replies && c.replies.length > 0) {
                            if (findAndInsert(c.replies)) return true;
                        }
                    }
                    return false;
                };

                if (findAndInsert(this.comments)) {
                    this.closeReplyInput(parentId);
                    this.expandedThreads.add(parentId);
                    this.renderComments();
                }
            }

            const response = await fetch(`/api/experiences/${this.experienceId}/comments`, {
                method: 'POST',
                headers: { ...Auth.getHeaders(), 'Content-Type': 'application/json' },
                body: JSON.stringify({ content, parent_id: parentId })
            });

            if (response.ok) {
                const confirmedComment = await response.json();

                // Update ID recursively
                const updateId = (list) => {
                    for (let i = 0; i < list.length; i++) {
                        if (list[i].id === tempId) {
                            list[i] = confirmedComment;
                            return true;
                        }
                        if (list[i].replies) {
                            if (updateId(list[i].replies)) return true;
                        }
                    }
                    return false;
                };

                updateId(this.comments);

                this.renderComments();
                this.updateCount();
            } else {
                // Revert
                const removeTemp = (list) => {
                    const idx = list.findIndex(c => c.id === tempId);
                    if (idx !== -1) {
                        list.splice(idx, 1);
                        return true;
                    }
                    for (let c of list) {
                        if (c.replies && removeTemp(c.replies)) return true;
                    }
                    return false;
                };
                removeTemp(this.comments);
                this.renderComments();
                UI.showToast('Failed to post comment', 'error');
            }
        } catch (error) {
            console.error(error);
            UI.showToast('Error posting comment', 'error');
        }
    },

    async toggleLike(commentId, btn) {
        if (!Auth.isAuthenticated()) {
            Auth.redirectToLogin();
            return;
        }

        // Prevent spamming
        if (btn.disabled) return;
        btn.disabled = true;

        // Find comment/reply
        let target = this.comments.find(c => c.id === commentId);
        let parent = null;
        if (!target) {
            // Check replies
            for (const c of this.comments) {
                if (c.replies) {
                    const r = c.replies.find(r => r.id === commentId);
                    if (r) {
                        target = r;
                        parent = c;
                        break;
                    }
                }
            }
        }

        if (!target) {
            btn.disabled = false;
            return;
        }

        // Optimistic Update
        const originalStatus = target.user_has_upvoted;
        const originalCount = target.upvote_count;

        target.user_has_upvoted = !target.user_has_upvoted;
        target.upvote_count += target.user_has_upvoted ? 1 : -1;
        this.renderComments(); // Re-render to show change immediately

        try {
            const response = await fetch(`/api/comments/${commentId}/upvote`, {
                method: 'POST',
                headers: Auth.getHeaders()
            });

            if (response.ok) {
                const data = await response.json();
                target.upvote_count = data.upvote_count;
                // Correct status confirmed by server is implied by action
                // but we already set it.
            } else {
                // Revert
                target.user_has_upvoted = originalStatus;
                target.upvote_count = originalCount;
                UI.showToast('Failed to like comment', 'error');
            }
        } catch (e) {
            // Revert
            target.user_has_upvoted = originalStatus;
            target.upvote_count = originalCount;
        } finally {
            this.renderComments();
            btn.disabled = false;
        }
    },

    renderComments() {
        if (!this.dom.list) return;
        this.dom.list.innerHTML = '';
        let sortedComments = [...this.comments];

        // Sorting logic (same as before)
        if (this.sortBy === 'newest') {
            // Sort by created_at desc, handling naive UTC strings
            sortedComments.sort((a, b) => {
                const dateA = a.created_at && !a.created_at.includes('Z') ? a.created_at + 'Z' : a.created_at;
                const dateB = b.created_at && !b.created_at.includes('Z') ? b.created_at + 'Z' : b.created_at;
                return new Date(dateB) - new Date(dateA);
            });
        } else if (this.sortBy === 'replies') {
            sortedComments.sort((a, b) => {
                const countA = this.countReplies(a);
                const countB = this.countReplies(b);
                if (countB !== countA) return countB - countA;
                return new Date(b.created_at) - new Date(a.created_at);
            });
        } else {
            sortedComments.sort((a, b) => {
                if (b.upvote_count !== a.upvote_count) return b.upvote_count - a.upvote_count;
                return new Date(b.created_at) - new Date(a.created_at);
            });
        }

        if (sortedComments.length === 0) {
            this.dom.list.innerHTML = '<p class="text-gray-500 text-center py-8">No comments yet.</p>';
            return;
        }

        sortedComments.forEach(comment => {
            this.dom.list.appendChild(this.buildCommentNode(comment, 0));
        });
    },

    countReplies(node) {
        let count = 0;
        if (node.replies) {
            count += node.replies.length;
            node.replies.forEach(r => count += this.countReplies(r));
        }
        return count;
    },

    buildCommentNode(comment, depth) {
        const node = document.createElement('div');
        node.id = `comment-node-${comment.id}`;
        node.className = 'group transition-colors duration-200 ease-in-out rounded-xl p-2';
        // Add left margin based on depth, but limit it to avoid squashing on mobile
        // depth 0 = 0, depth 1 = pl-12 (approx), etc.
        // We can just nest them physically in the DOM container `replies-list`.

        const avatarInitial = (comment.author_name || 'U').charAt(0).toUpperCase();
        const hasReplies = comment.replies && comment.replies.length > 0;
        const replyCount = hasReplies ? comment.replies.length : 0;

        const likedClass = comment.user_has_upvoted ? 'text-blue-600 dark:text-blue-400' : 'text-gray-800 dark:text-gray-200';
        const fillAttr = comment.user_has_upvoted ? 'currentColor' : 'none';

        // Adjust avatar size for deeper levels if desired, or keep uniform. keeping uniform for simplicity.
        const avatarSize = depth > 0 ? 'w-8 h-8 text-xs' : 'w-10 h-10 text-sm';

        node.innerHTML = `
            <div class="flex gap-4">
                <div class="flex-shrink-0">
                    <div class="${avatarSize} rounded-full bg-purple-600 flex items-center justify-center text-white font-bold select-none shadow-sm">
                        ${avatarInitial}
                    </div>
                </div>
                <div class="flex-1 min-w-0">
                    <div class="flex items-center gap-2 mb-1">
                        <span class="text-xs font-bold text-gray-900 dark:text-gray-100 cursor-pointer hover:text-gray-600 transition-colors">@${(comment.author_name || 'user').replace(/\s+/g, '').toLowerCase()}</span>
                        <span class="text-xs text-gray-500 hover:text-gray-700 cursor-pointer">${UI.formatDateRelative(comment.created_at)}</span>
                    </div>
                    <div class="text-sm text-gray-900 dark:text-gray-100 whitespace-pre-wrap leading-relaxed break-words">${comment.content}</div>
                    
                    <div class="flex items-center gap-2 mt-2 group/actions">
                        <button class="flex items-center gap-1.5 ${likedClass} hover:bg-gray-100 dark:hover:bg-zinc-800 p-2 -ml-2 rounded-full transition-colors" title="Like" onclick="CommentSystem.toggleLike('${comment.id}', this)">
                            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="${fillAttr}" stroke="currentColor" stroke-width="2"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path></svg>
                            <span class="text-xs font-medium">${comment.upvote_count || 0}</span>
                        </button>
                        ${this.allowComments ? `<button class="px-3 py-1 ml-1 rounded-full text-xs font-bold text-gray-800 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-zinc-800 transition-colors" onclick="CommentSystem.openReplyInput('${comment.id}')">Reply</button>` : ''}
                        
                        <!-- Kebab Menu -->
                        <div class="relative ml-auto">
                            <button class="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-zinc-800 text-gray-500 dark:text-gray-400" onclick="event.stopPropagation(); CommentSystem.toggleMenu('${comment.id}')">
                                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>
                            </button>
                            <div id="menu-${comment.id}" class="hidden absolute right-0 top-full mt-1 w-32 bg-white dark:bg-zinc-800 rounded-lg shadow-lg border border-gray-100 dark:border-zinc-700 py-1 z-10" onmouseleave="CommentSystem.closeMenu('${comment.id}')">
                                <button class="w-full text-left px-4 py-2 text-xs text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 flex items-center gap-2" onclick="CommentSystem.reportComment('${comment.id}')">
                                    <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>
                                    Report
                                </button>
                            </div>
                        </div>
                    </div>
                    
                    <div id="reply-input-${comment.id}" class="hidden flex gap-3 mt-3 mb-4">
                         <div class="w-8 h-8 rounded-full bg-purple-600 flex items-center justify-center text-white text-xs font-semibold flex-shrink-0 select-none">${(this.currentUser?.name || 'U').charAt(0).toUpperCase()}</div>
                        <div class="flex-1">
                            <div class="border-b border-gray-300 dark:border-zinc-700 focus-within:border-black dark:focus-within:border-white transition-colors pb-1">
                                <textarea class="w-full bg-transparent border-none p-0 text-sm focus:ring-0 text-gray-900 dark:text-white resize-none h-6 placeholder-gray-500" placeholder="Reply..." rows="1" oninput="CommentSystem.autoResizeTextarea(this)"></textarea>
                            </div>
                            <div class="flex justify-end gap-2 mt-2">
                                <button type="button" class="px-3 py-1.5 text-xs font-medium text-gray-900 dark:text-gray-100 hover:bg-gray-200 dark:hover:bg-zinc-800 rounded-full transition-colors" onclick="CommentSystem.closeReplyInput('${comment.id}')">Cancel</button>
                                <button type="button" class="px-3 py-1.5 text-xs font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors" onclick="CommentSystem.submitReply('${comment.id}')">Reply</button>
                            </div>
                        </div>
                    </div>

                    ${hasReplies ? `
                         <!-- For top level, use toggle. For deeper levels, maybe just show? Let's use toggle everywhere for cleanliness. -->
                        <div id="replies-toggle-top-${comment.id}" class="flex gap-3 mt-1 ${this.expandedThreads.has(comment.id) ? 'hidden' : ''}">
                            <button class="flex items-center gap-2 text-blue-600 dark:text-blue-400 text-xs font-bold hover:bg-blue-50 dark:hover:bg-blue-900/30 px-3 py-1.5 ml-0 rounded-full transition-colors" onclick="CommentSystem.toggleReplies('${comment.id}')">
                                <svg class="w-3.5 h-3.5 transform transition-transform duration-200 rotate-180" viewBox="0 0 24 24" fill="currentColor"><path d="M12 8l-6 6 1.41 1.41L12 10.83l4.59 4.58L18 14z"/></svg>
                                <span>${replyCount} repl${replyCount !== 1 ? 'ies' : 'y'}</span>
                            </button>
                        </div>
                    ` : ''}
                </div>
            </div>

            <div id="replies-list-${comment.id}" class="${this.expandedThreads.has(comment.id) ? '' : 'hidden'} mt-2 relative pl-4 md:pl-8">
            </div>
        `;

        // Recursively append replies
        if (hasReplies) {
            const container = node.querySelector(`#replies-list-${comment.id}`);
            const repliesWrapper = document.createElement('div');
            repliesWrapper.className = 'flex flex-col gap-4';

            comment.replies.forEach(reply => {
                repliesWrapper.appendChild(this.buildCommentNode(reply, depth + 1));
            });
            container.appendChild(repliesWrapper);

            // Add "Hide replies" button at the bottom
            const hideBtnDiv = document.createElement('div');
            hideBtnDiv.className = 'mt-3 mb-1';
            hideBtnDiv.innerHTML = `
                <button class="flex items-center gap-2 text-blue-600 dark:text-blue-400 text-xs font-bold hover:bg-blue-50 dark:hover:bg-blue-900/30 px-3 py-1.5 ml-0 rounded-full transition-colors" onclick="CommentSystem.toggleReplies('${comment.id}')">
                         <svg class="w-3.5 h-3.5 transform transition-transform duration-200" viewBox="0 0 24 24" fill="currentColor"><path d="M12 8l-6 6 1.41 1.41L12 10.83l4.59 4.58L18 14z"/></svg>
                        <span>Show less</span>
                    </button>
                `;
            container.appendChild(hideBtnDiv);
        }

        return node;
    },

    toggleReplies(commentId) {
        const topToggle = document.getElementById(`replies-toggle-top-${commentId}`);
        const list = document.getElementById(`replies-list-${commentId}`);

        if (list) {
            const isHidden = list.classList.contains('hidden');
            if (isHidden) {
                list.classList.remove('hidden');
                if (topToggle) topToggle.classList.add('hidden');
                this.expandedThreads.add(commentId);
            } else {
                list.classList.add('hidden');
                if (topToggle) topToggle.classList.remove('hidden');
                this.expandedThreads.delete(commentId);
            }
        }
    },

    openReplyInput(commentId) {
        if (this.openReplyId === commentId) {
            this.closeReplyInput(commentId);
            return;
        }
        if (this.openReplyId && this.openReplyId !== commentId) {
            this.closeReplyInput(this.openReplyId);
        }
        const container = document.getElementById(`reply-input-${commentId}`);
        if (container) {
            container.classList.remove('hidden');
            container.querySelector('textarea').focus();
            this.openReplyId = commentId;
        }
    },

    closeReplyInput(commentId) {
        const container = document.getElementById(`reply-input-${commentId}`);
        if (container) {
            container.classList.add('hidden');
            const ta = container.querySelector('textarea');
            ta.value = '';
            ta.style.height = 'auto';
            this.openReplyId = null;
        }
    },

    toggleMenu(commentId) {
        const menu = document.getElementById(`menu-${commentId}`);
        const node = document.getElementById(`comment-node-${commentId}`);

        if (menu && node) {
            const isHidden = menu.classList.contains('hidden');
            if (isHidden) {
                menu.classList.remove('hidden');
                node.classList.add('bg-gray-100', 'dark:bg-zinc-800');
            } else {
                menu.classList.add('hidden');
                node.classList.remove('bg-gray-100', 'dark:bg-zinc-800');
            }
        }
    },

    closeMenu(commentId) {
        const menu = document.getElementById(`menu-${commentId}`);
        const node = document.getElementById(`comment-node-${commentId}`);

        if (menu) menu.classList.add('hidden');
        if (node) node.classList.remove('bg-gray-100', 'dark:bg-zinc-800');
    },

    async reportComment(commentId) {
        if (!Auth.isAuthenticated()) {
            Auth.redirectToLogin();
            return;
        }

        // Hide menu
        this.closeMenu(commentId);

        // Prompt for reason
        const reason = prompt("Please provide a reason for reporting this comment:");

        // Safe Cancel: if null (cancel) or empty string, abort
        if (reason === null || reason.trim() === "") {
            return;
        }

        try {
            const url = `/api/comments/${commentId}/report?reason=${encodeURIComponent(reason)}`;

            const res = await fetch(url, {
                method: 'POST',
                headers: Auth.getHeaders()
            });

            if (res.ok) {
                UI.showToast('Report submitted successfully. Thank you.', 'success');
            } else if (res.status === 409) {
                UI.showToast('You have already reported this comment.', 'info');
            } else {
                UI.showToast('Failed to submit report.', 'error');
            }
        } catch (error) {
            console.error(error);
            UI.showToast('Error reporting comment.', 'error');
        }
    },

    submitReply(inputContextId) {
        if (!Auth.isAuthenticated()) {
            Auth.redirectToLogin();
            return;
        }

        const container = document.getElementById(`reply-input-${inputContextId}`);
        if (!container) return;
        const val = container.querySelector('textarea').value.trim();

        // Pass the ID directly to allow deep nesting
        if (val) this.postComment(val, inputContextId);
    }
};

window.CommentSystem = CommentSystem;
