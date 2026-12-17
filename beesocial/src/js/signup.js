/* signup.js
   Handles the signup form. We check the input here so the user gets quick feedback,
   and the server checks it again because a browser check can be skipped. */

redirectIfLoggedIn();

const signupForm = document.getElementById("signupForm");
setupShowPassword("showPassword", ["password", "confirmPassword"]);

signupForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  clearMessage("message");

  const displayName = document.getElementById("displayName").value.trim();
  const username = document.getElementById("username").value.trim().toLowerCase();
  const password = document.getElementById("password").value;
  const confirmPassword = document.getElementById("confirmPassword").value;
  const agreed = document.getElementById("agree").checked;

  // VALIDATION
  // Each check stops the function and shows one clear message.
  if (displayName.length < 1 || displayName.length > 30) {
    showMessage("message", "Display name must be 1 to 30 characters.", "error");
    return;
  }

  // This pattern allows only lowercase letters, numbers, and underscores.
  if (/^[a-z0-9_]{3,15}$/.test(username) === false) {
    showMessage("message", "Username must be 3 to 15 characters. Use letters, numbers, or underscores only.", "error");
    return;
  }

  if (password.length < 8 || /[0-9]/.test(password) === false || /[a-zA-Z]/.test(password) === false) {
    showMessage("message", "Password must be at least 8 characters with letters and numbers.", "error");
    return;
  }

  if (password !== confirmPassword) {
    showMessage("message", "Passwords do not match.", "error");
    return;
  }

  if (agreed === false) {
    showMessage("message", "Please agree to the privacy promise first.", "error");
    return;
  }

  // CREATE THE ACCOUNT
  // The server hashes the password. It also rejects a username that is already taken.
  const button = signupForm.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    await apiRequest("POST", "/auth/signup", {
      json: { username: username, display_name: displayName, password: password },
      noRedirect: true
    });
    // Log in right away so the new user lands on the feed.
    const data = await apiRequest("POST", "/auth/login", {
      form: { username: username, password: password },
      noRedirect: true
    });
    startSession(data.access_token);
    window.location.href = "feed.html";
  } catch (error) {
    showMessage("message", error.message, "error");
    button.disabled = false;
  }
});
