/* settings.js
   Lets the user edit their profile, change their password, or delete their account. */

let currentUser = null;

startSettings();

async function startSettings() {
  currentUser = await requireLogin();
  if (currentUser !== null) {
    fillProfileForm();
  }
}

// Put the saved profile values into the form and build the color options.
function fillProfileForm() {
  document.getElementById("displayName").value = currentUser.display_name;
  document.getElementById("bio").value = currentUser.bio;

  const select = document.getElementById("avatarColor");
  for (let i = 0; i < AVATAR_COLORS.length; i++) {
    const option = document.createElement("option");
    option.value = AVATAR_COLORS[i].value;
    option.textContent = AVATAR_COLORS[i].name;
    if (AVATAR_COLORS[i].value === currentUser.color) {
      option.selected = true;
    }
    select.appendChild(option);
  }
}

// EDIT PROFILE
document.getElementById("profileForm").addEventListener("submit", async function (event) {
  event.preventDefault();

  const displayName = document.getElementById("displayName").value.trim();
  const bio = document.getElementById("bio").value.trim();
  const color = document.getElementById("avatarColor").value;

  if (displayName.length < 1 || displayName.length > 30) {
    showMessage("profileMessage", "Display name must be 1 to 30 characters.", "error");
    return;
  }

  if (bio.length > 120) {
    showMessage("profileMessage", "Bio can only be 120 characters long.", "error");
    return;
  }

  try {
    currentUser = await apiRequest("PATCH", "/users/me", {
      json: { display_name: displayName, bio: bio, color: color }
    });
    currentUserCache = currentUser;
    showMessage("profileMessage", "Profile saved.", "success");
  } catch (error) {
    showMessage("profileMessage", error.message, "error");
  }
});

// CHANGE PASSWORD
document.getElementById("passwordForm").addEventListener("submit", async function (event) {
  event.preventDefault();

  const currentPassword = document.getElementById("currentPassword").value;
  const newPassword = document.getElementById("newPassword").value;
  const confirmNewPassword = document.getElementById("confirmNewPassword").value;

  if (newPassword.length < 8 || /[0-9]/.test(newPassword) === false || /[a-zA-Z]/.test(newPassword) === false) {
    showMessage("passwordMessage", "New password must be at least 8 characters with letters and numbers.", "error");
    return;
  }

  if (newPassword !== confirmNewPassword) {
    showMessage("passwordMessage", "New passwords do not match.", "error");
    return;
  }

  try {
    // The server checks the old password. Changing it logs out every older session,
    // so the server sends back a fresh token for this one.
    const data = await apiRequest("POST", "/users/me/password", {
      json: { current_password: currentPassword, new_password: newPassword }
    });
    startSession(data.access_token);
    document.getElementById("passwordForm").reset();
    showMessage("passwordMessage", "Password changed. Other devices were logged out.", "success");
  } catch (error) {
    showMessage("passwordMessage", error.message, "error");
  }
});

// DOWNLOAD MY DATA
// The server builds a JSON copy of the user's own information. The password is not included.
document.getElementById("exportBtn").onclick = async function () {
  try {
    const data = await apiRequest("GET", "/users/me/export");

    // A Blob is a file made in memory. We make a hidden link to it and click it.
    const file = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "beesocial-data-" + currentUser.username + ".json";
    link.click();
    URL.revokeObjectURL(link.href);

    showMessage("exportMessage", "Your data file was downloaded.", "success");
  } catch (error) {
    showMessage("exportMessage", error.message, "error");
  }
};

// DELETE ACCOUNT
// The server removes the user, their buzzes, their replies, and their honey on other buzzes.
document.getElementById("deleteBtn").onclick = async function () {
  const sure = confirm("This will delete your account, your buzzes, and your replies. This cannot be undone. Continue?");
  if (sure === false) {
    return;
  }

  try {
    await apiRequest("DELETE", "/users/me");
  } catch (error) {
    showApiError(error);
    return;
  }

  endSession();
  window.location.href = root + "index.html";
};
