/* profile.js
   Shows the logged in user's profile, simple stats, and their own posts. */

let currentUser = null;

startProfile();

async function startProfile() {
  currentUser = await requireLogin();
  if (currentUser !== null) {
    showProfile();
    renderMyPosts();
  }
}

function showProfile() {
  const header = document.getElementById("profileHeader");
  const joinedDate = new Date(currentUser.created_at).toLocaleDateString();

  let bio = currentUser.bio;
  if (bio === "") {
    bio = "No bio yet. You can add one in settings.";
  }

  header.innerHTML =
    '<div class="avatar avatar-big" style="background-color: ' + escapeHtml(currentUser.color) + '">' +
    escapeHtml(getInitial(currentUser.display_name)) + "</div>" +
    "<h1>" + escapeHtml(currentUser.display_name) + "</h1>" +
    '<p class="handle">@' + escapeHtml(currentUser.username) + " | Joined " + joinedDate + "</p>" +
    "<p>" + escapeHtml(bio) + "</p>" +
    '<a class="btn btn-outline" href="settings.html">Edit profile</a>';
}

// The server counts the stats and sends only this user's posts.
async function renderMyPosts() {
  let myPosts;
  let stats;
  try {
    myPosts = await apiRequest("GET", "/users/me/posts");
    stats = await apiRequest("GET", "/users/me/stats");
  } catch (error) {
    document.getElementById("postList").innerHTML = '<div class="card empty">' + escapeHtml(error.message) + "</div>";
    return;
  }

  document.getElementById("statPosts").textContent = stats.buzzes;
  document.getElementById("statReplies").textContent = stats.replies;
  document.getElementById("statLikes").textContent = stats.honey_received;
  document.getElementById("statAnonymous").textContent = stats.anonymous_buzzes;

  let html = "";
  for (let i = 0; i < myPosts.length; i++) {
    html += buildPostHtml(myPosts[i]);
  }

  if (myPosts.length === 0) {
    html = '<div class="card empty">You have not buzzed yet. Fly over to the feed and say hello.</div>';
  }

  document.getElementById("postList").innerHTML = html;
  activatePostButtons(renderMyPosts);
}
