/* login.js
   Handles the login form. The server checks the password and replies with a token. */

// A user who is already logged in does not need this page.
redirectIfLoggedIn();

const loginForm = document.getElementById("loginForm");
setupShowPassword("showPassword", ["password"]);

loginForm.addEventListener("submit", async function (event) {
  // Stop the page from reloading.
  event.preventDefault();
  clearMessage("message");

  const username = document.getElementById("username").value.trim().toLowerCase();
  const password = document.getElementById("password").value;
  const button = loginForm.querySelector("button[type=submit]");
  button.disabled = true;

  try {
    // The login route expects form data, not JSON.
    const data = await apiRequest("POST", "/auth/login", {
      form: { username: username, password: password },
      noRedirect: true
    });
    startSession(data.access_token);
    window.location.href = "feed.html";
  } catch (error) {
    // The server counts wrong tries and locks the form after five.
    // Its message never says which part was wrong. This keeps usernames private.
    showMessage("message", error.message, "error");
    button.disabled = false;
  }
});
