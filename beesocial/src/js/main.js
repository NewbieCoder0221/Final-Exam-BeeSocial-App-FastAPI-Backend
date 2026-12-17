/* main.js
   Shared code for every page of BEESocial version 3.0.
   Each page loads this file first and then loads its own page script.
   Version 3.0 talks to the FastAPI server. The server keeps the accounts,
   buzzes, replies, and honey in a database. The browser keeps only the
   login token and the day or night theme. */

// The root path makes links work from index.html and from the pages folder.
// Each page sets it in the body tag using data-root.
const root = document.body.dataset.root || "";

// Where the API lives. The FastAPI server also serves these pages, so "/api" works as is.
// If you open the pages with another server (for example Live Server on port 5500),
// set this before main.js loads:  window.BEESOCIAL_API_BASE = "http://127.0.0.1:8000/api";
const API_BASE = window.BEESOCIAL_API_BASE || "/api";

// Every saved item starts with this prefix.
const KEY_PREFIX = "beesocial_";

// Autumn colors a user can pick for their avatar. The server accepts only these.
const AVATAR_COLORS = [
  { name: "Maple", value: "#a63d2f" },
  { name: "Pumpkin", value: "#c65d1e" },
  { name: "Honey", value: "#9a6a12" },
  { name: "Olive", value: "#6b6b1f" },
  { name: "Plum", value: "#7a3b5e" },
  { name: "Bark", value: "#5a3a22" }
];

// Ids of the buzzes that currently show their replies.
// This stays in memory only, so it resets when the page reloads.
let openReplies = [];

// The logged in user, kept in memory after the first request.
let currentUserCache = null;


/* STORAGE HELPERS
   Only small things are kept in the browser now: the theme and the login token. */

function saveItem(key, value) {
  localStorage.setItem(KEY_PREFIX + key, value);
}

function loadItem(key) {
  return localStorage.getItem(KEY_PREFIX + key);
}


/* API HELPERS
   Every request to the server goes through apiRequest.
   It adds the login token, turns errors into readable messages,
   and sends the user to the login page if the token is no longer valid. */

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// The server sends errors as { detail: "text" } or, for bad input, { detail: [ {msg: "..."} ] }.
function readErrorMessage(data, status) {
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (data && Array.isArray(data.detail) && data.detail.length > 0) {
    return String(data.detail[0].msg).replace("Value error, ", "");
  }
  return "Something went wrong (error " + status + "). Please try again.";
}

// options.json sends a JSON body. options.form sends form data (the login uses this).
// options.noRedirect keeps a 401 from sending the user to the login page.
async function apiRequest(method, path, options) {
  options = options || {};
  const headers = {};
  const token = getToken();
  if (token !== null) {
    headers["Authorization"] = "Bearer " + token;
  }

  let body;
  if (options.form !== undefined) {
    headers["Content-Type"] = "application/x-www-form-urlencoded";
    body = new URLSearchParams(options.form).toString();
  } else if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }

  let response;
  try {
    response = await fetch(API_BASE + path, { method: method, headers: headers, body: body });
  } catch (error) {
    throw new ApiError(0, "Cannot reach the BEESocial server. Is it running?");
  }

  if (response.status === 204) {
    return null;
  }

  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    // The reply had no JSON. We still report the status below.
  }

  if (response.ok === false) {
    if (response.status === 401 && options.noRedirect !== true) {
      // The token is missing, expired, or was replaced. Start again at the login page.
      endSession();
      window.location.href = root + "pages/login.html";
    }
    throw new ApiError(response.status, readErrorMessage(data, response.status));
  }
  return data;
}

// Shows an error from a button click, where there is no message box on the page.
function showApiError(error) {
  alert(error.message);
}


/* SESSION HELPERS
   The login token is kept in sessionStorage on purpose.
   It is cleared when the tab closes, so a shared computer is safer. */

function getToken() {
  return sessionStorage.getItem(KEY_PREFIX + "token");
}

function startSession(token) {
  sessionStorage.setItem(KEY_PREFIX + "token", token);
  currentUserCache = null;
}

function endSession() {
  sessionStorage.removeItem(KEY_PREFIX + "token");
  currentUserCache = null;
}

// Asks the server who the token belongs to. Returns null when nobody is logged in.
async function getCurrentUser() {
  if (getToken() === null) {
    return null;
  }
  if (currentUserCache !== null) {
    return currentUserCache;
  }
  try {
    currentUserCache = await apiRequest("GET", "/users/me", { noRedirect: true });
    return currentUserCache;
  } catch (error) {
    if (error.status === 401) {
      endSession();
    }
    return null;
  }
}

// Used by pages that need a logged in user. Sends guests to the login page.
async function requireLogin() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = root + "pages/login.html";
  }
  return user;
}

// Used by login and signup so logged in users skip them.
async function redirectIfLoggedIn() {
  if ((await getCurrentUser()) !== null) {
    window.location.href = root + "pages/feed.html";
  }
}

function logout() {
  endSession();
  window.location.href = root + "pages/login.html";
}

// Connects a checkbox to password fields so the user can show or hide them.
function setupShowPassword(checkboxId, fieldIds) {
  const box = document.getElementById(checkboxId);
  box.onchange = function () {
    for (let i = 0; i < fieldIds.length; i++) {
      document.getElementById(fieldIds[i]).type = box.checked ? "text" : "password";
    }
  };
}


/* SMALL UTILITY FUNCTIONS */

// Stops user text from being read as HTML code.
// This protects the page from script injection when we use innerHTML.
function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getInitial(name) {
  return name.trim().charAt(0).toUpperCase() || "?";
}

function timeAgo(timestamp) {
  const seconds = Math.floor((Date.now() - new Date(timestamp).getTime()) / 1000);
  if (seconds < 60) {
    return "just now";
  }
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return minutes + " min ago";
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return hours + " hr ago";
  }
  const days = Math.floor(hours / 24);
  if (days === 1) {
    return "1 day ago";
  }
  return days + " days ago";
}

// Shows a success or error message inside the element with the given id.
function showMessage(elementId, text, type) {
  const box = document.getElementById(elementId);
  box.textContent = text;
  box.className = "message " + type;
}

function clearMessage(elementId) {
  const box = document.getElementById(elementId);
  box.textContent = "";
  box.className = "message";
}


/* DAY AND NIGHT THEME
   The choice is saved so it stays the same on every page. */

function applyTheme() {
  if (loadItem("theme") === "night") {
    document.body.classList.add("night");
  } else {
    document.body.classList.remove("night");
  }
}

function toggleTheme() {
  const isNight = loadItem("theme") === "night";
  saveItem("theme", isNight ? "day" : "night");
  applyTheme();

  // Update the label on the button.
  document.getElementById("themeBtn").textContent = isNight ? "Night mode" : "Day mode";
}


/* POST AND REPLY HELPERS
   These are used by both the feed page and the profile page.
   The server decides who may delete what. The can_delete and is_owner
   flags only tell us which buttons to draw. */

// Works out how to show the author of a buzz or a reply.
// The server sends author = null for anonymous items, so the name never reaches the browser.
function getAuthorInfo(item) {
  if (item.author === null) {
    return { name: "Anonymous", handle: "", color: "#5a3a22", initial: "?" };
  }
  const name = item.author.display_name;
  return { name: name, handle: "@" + item.author.username, color: item.author.color, initial: getInitial(name) };
}

// Builds the HTML text for the replies under one buzz.
function buildRepliesHtml(post) {
  const replies = post.replies;
  let html = '<div class="replies">';

  for (let i = 0; i < replies.length; i++) {
    const reply = replies[i];
    const info = getAuthorInfo(reply);

    html += '<div class="reply">';
    html += '<div class="avatar avatar-small" style="background-color: ' + escapeHtml(info.color) + '">' + escapeHtml(info.initial) + "</div>";
    html += '<div class="reply-body">';
    html += "<div><strong>" + escapeHtml(info.name) + '</strong> <span class="handle">' + escapeHtml(info.handle) + '</span> <span class="time">' + timeAgo(reply.created_at) + "</span></div>";
    html += '<p class="reply-text">' + escapeHtml(reply.text) + "</p>";
    if (reply.can_delete) {
      html += '<button type="button" class="reply-delete" data-post="' + post.id + '" data-reply="' + reply.id + '">Remove</button>';
    }
    html += "</div></div>";
  }

  if (replies.length === 0) {
    html += '<p class="hint">No replies yet. Be the first bee to answer.</p>';
  }

  html += '<form class="reply-form" data-id="' + post.id + '">';
  html += '<input type="text" class="reply-input" maxlength="140" placeholder="Reply to this buzz...">';
  html += '<div class="reply-options"><div class="check-row"><input type="checkbox" class="reply-anon"><label>Anonymous</label></div>';
  html += '<button type="submit" class="btn btn-small">Reply</button></div>';
  html += "</form></div>";
  return html;
}

// Builds the HTML text for one buzz card.
function buildPostHtml(post) {
  const info = getAuthorInfo(post);
  const repliesOpen = openReplies.includes(post.id);

  let html = '<article class="card post"><div class="post-main">';
  html += '<div class="avatar" style="background-color: ' + escapeHtml(info.color) + '">' + escapeHtml(info.initial) + "</div>";
  html += '<div class="post-body">';
  html += '<div class="post-header"><strong>' + escapeHtml(info.name) + "</strong> ";
  html += '<span class="handle">' + escapeHtml(info.handle) + "</span> ";
  html += '<span class="time">' + timeAgo(post.created_at) + "</span>";

  // Only the owner can see that an anonymous buzz is theirs.
  if (post.anonymous === true && post.is_owner) {
    html += ' <span class="badge">Anonymous, only you know it is yours</span>';
  }

  html += "</div>";
  html += '<p class="post-text">' + escapeHtml(post.text) + "</p>";
  html += '<div class="post-actions">';
  html += '<button class="like-btn' + (post.liked_by_me ? " liked" : "") + '" data-id="' + post.id + '" data-liked="' + post.liked_by_me + '">';
  html += '<img src="' + root + 'assets/img/honey.svg" alt="">Honey ' + post.like_count + "</button>";
  html += '<button class="reply-toggle' + (repliesOpen ? " liked" : "") + '" data-id="' + post.id + '">Replies ' + post.reply_count + "</button>";

  if (post.can_delete) {
    html += '<button class="delete-btn" data-id="' + post.id + '">Delete</button>';
  }

  html += "</div></div></div>";

  if (repliesOpen) {
    html += buildRepliesHtml(post);
  }

  html += "</article>";
  return html;
}

// Adds click actions to every button and form on the post cards.
// The refresh function loads the posts again and redraws the list after a change.
function activatePostButtons(refresh) {
  // Give honey, or take it back.
  const likeButtons = document.getElementsByClassName("like-btn");
  for (let i = 0; i < likeButtons.length; i++) {
    likeButtons[i].onclick = async function () {
      const method = this.dataset.liked === "true" ? "DELETE" : "PUT";
      try {
        await apiRequest(method, "/posts/" + this.dataset.id + "/like");
      } catch (error) {
        showApiError(error);
      }
      refresh();
    };
  }

  const deleteButtons = document.getElementsByClassName("delete-btn");
  for (let i = 0; i < deleteButtons.length; i++) {
    deleteButtons[i].onclick = async function () {
      if (confirm("Delete this buzz for good?")) {
        try {
          await apiRequest("DELETE", "/posts/" + this.dataset.id);
        } catch (error) {
          showApiError(error);
        }
        refresh();
      }
    };
  }

  // Open or close the replies of a buzz. This needs no server call.
  const replyToggles = document.getElementsByClassName("reply-toggle");
  for (let i = 0; i < replyToggles.length; i++) {
    replyToggles[i].onclick = function () {
      const id = Number(this.dataset.id);
      const position = openReplies.indexOf(id);
      if (position === -1) {
        openReplies.push(id);
      } else {
        openReplies.splice(position, 1);
      }
      refresh();
    };
  }

  // Send a new reply.
  const replyForms = document.getElementsByClassName("reply-form");
  for (let i = 0; i < replyForms.length; i++) {
    replyForms[i].onsubmit = async function (event) {
      event.preventDefault();
      const text = this.getElementsByClassName("reply-input")[0].value.trim();
      const anonymous = this.getElementsByClassName("reply-anon")[0].checked;
      if (text === "" || text.length > 140) {
        return;
      }
      try {
        await apiRequest("POST", "/posts/" + this.dataset.id + "/replies", { json: { text: text, anonymous: anonymous } });
      } catch (error) {
        showApiError(error);
      }
      refresh();
    };
  }

  // Remove a reply.
  const replyDeletes = document.getElementsByClassName("reply-delete");
  for (let i = 0; i < replyDeletes.length; i++) {
    replyDeletes[i].onclick = async function () {
      try {
        await apiRequest("DELETE", "/posts/" + this.dataset.post + "/replies/" + this.dataset.reply);
      } catch (error) {
        showApiError(error);
      }
      refresh();
    };
  }
}


/* NAVIGATION BAR
   Built with JavaScript so every page shows the same menu.
   The menu changes depending on whether the user is logged in. */

function buildNavbar() {
  const nav = document.getElementById("navbar");
  if (nav === null) {
    return;
  }

  // The token tells us if someone is logged in. The server checks it on every page that needs it.
  const loggedIn = getToken() !== null;

  let links = [
    { text: "Home", file: "index.html" },
    { text: "About", file: "pages/about.html" },
    { text: "Privacy", file: "pages/privacy.html" }
  ];

  if (loggedIn) {
    links.push({ text: "Feed", file: "pages/feed.html" });
    links.push({ text: "Profile", file: "pages/profile.html" });
    links.push({ text: "Settings", file: "pages/settings.html" });
  } else {
    links.push({ text: "Log in", file: "pages/login.html" });
    links.push({ text: "Sign up", file: "pages/signup.html" });
  }

  let linksHtml = "";
  for (let i = 0; i < links.length; i++) {
    // The link for the page we are on gets the active class.
    let activeClass = "";
    const path = window.location.pathname;
    if (path.endsWith(links[i].file) || (links[i].file === "index.html" && path.endsWith("/"))) {
      activeClass = ' class="active"';
    }
    linksHtml += '<a href="' + root + links[i].file + '"' + activeClass + ">" + links[i].text + "</a>";
  }

  const themeLabel = loadItem("theme") === "night" ? "Day mode" : "Night mode";
  linksHtml += '<button type="button" id="themeBtn">' + themeLabel + "</button>";

  if (loggedIn) {
    linksHtml += '<button type="button" id="logoutBtn">Log out</button>';
  }

  nav.className = "navbar";
  nav.innerHTML =
    '<div class="nav-inner">' +
    '<a class="brand" href="' + root + 'index.html">' +
    '<img src="' + root + 'assets/img/logo.svg" alt="BEESocial bee logo">BEESocial</a>' +
    '<div class="nav-links">' + linksHtml + "</div></div>";

  document.getElementById("themeBtn").onclick = toggleTheme;
  if (loggedIn) {
    document.getElementById("logoutBtn").onclick = logout;
  }
}

applyTheme();
buildNavbar();
