/* feed.js
   Main feed page. Users can write posts, search, like, and delete posts.
   The server does the searching and sorting. */

const postForm = document.getElementById("postForm");
const postText = document.getElementById("postText");
const charCount = document.getElementById("charCount");
const searchInput = document.getElementById("searchInput");
const sortSelect = document.getElementById("sortSelect");
const postList = document.getElementById("postList");

const MAX_POST_LENGTH = 200;

let currentUser = null;
let searchTimer = null;

startFeed();

async function startFeed() {
  currentUser = await requireLogin();
  // If requireLogin sent the user away, currentUser is null and we do nothing.
  if (currentUser !== null) {
    showSidebar();
    renderPosts();
  }
}

// Fills the left card with the user's own info.
function showSidebar() {
  const sidebar = document.getElementById("sidebar");
  sidebar.innerHTML =
    '<div class="avatar avatar-big" style="background-color: ' + escapeHtml(currentUser.color) + '">' +
    escapeHtml(getInitial(currentUser.display_name)) + "</div>" +
    "<h3>" + escapeHtml(currentUser.display_name) + "</h3>" +
    '<p class="handle">@' + escapeHtml(currentUser.username) + "</p>" +
    '<a class="btn btn-outline" href="profile.html">View profile</a>' +
    '<div class="tip"><strong>Privacy tip</strong><br>' +
    "Use the anonymous option when you want to share a buzz without your name.</div>";
}

// Asks the server for the posts that match the search box and the sort choice.
async function renderPosts() {
  const params = new URLSearchParams({ sort: sortSelect.value });
  const search = searchInput.value.trim();
  if (search !== "") {
    params.set("search", search);
  }

  let posts;
  try {
    posts = await apiRequest("GET", "/posts?" + params.toString());
  } catch (error) {
    postList.innerHTML = '<div class="card empty">' + escapeHtml(error.message) + "</div>";
    return;
  }

  let html = "";
  for (let i = 0; i < posts.length; i++) {
    html += buildPostHtml(posts[i]);
  }

  if (posts.length === 0) {
    html = '<div class="card empty">No buzzes found. The hive is quiet.</div>';
  }

  postList.innerHTML = html;
  activatePostButtons(renderPosts);
}

// Update the character counter while typing.
postText.oninput = function () {
  charCount.textContent = postText.value.length + " / " + MAX_POST_LENGTH;
};

// Search while typing. We wait a moment after the last key so we do not call the server on every letter.
searchInput.oninput = function () {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(renderPosts, 250);
};
sortSelect.onchange = renderPosts;

postForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  clearMessage("message");

  const text = postText.value.trim();

  if (text === "") {
    showMessage("message", "Write something before you buzz.", "error");
    return;
  }

  if (text.length > MAX_POST_LENGTH) {
    showMessage("message", "Buzzes can only be " + MAX_POST_LENGTH + " characters long.", "error");
    return;
  }

  try {
    await apiRequest("POST", "/posts", {
      json: { text: text, anonymous: document.getElementById("postAnonymous").checked }
    });
  } catch (error) {
    showMessage("message", error.message, "error");
    return;
  }

  postForm.reset();
  charCount.textContent = "0 / " + MAX_POST_LENGTH;
  showMessage("message", "Your buzz is live in the hive.", "success");
  renderPosts();
});
