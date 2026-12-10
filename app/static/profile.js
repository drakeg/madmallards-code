(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const status = $("profile-status");
  async function loadProfile() {
    try {
      const response = await fetch("/api/v1/profile", {cache: "no-store"});
      if (!response.ok) throw new Error("Unable to load your profile");
      const profile = await response.json();
      $("profile-username").textContent = profile.username;
      $("profile-role").textContent = profile.is_admin ? "Administrator" : "Member";
    } catch (error) {
      $("profile-username").textContent = "Unavailable";
      status.textContent = error.message;
    }
  }
  $("password-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const current = $("current-password");
    const next = $("new-password");
    const confirm = $("confirm-password");
    const button = $("change-password");
    if (next.value.length < 12) {
      status.textContent = "Use at least 12 characters.";
      return;
    }
    if (next.value !== confirm.value) {
      status.textContent = "The new passwords do not match.";
      return;
    }
    button.disabled = true;
    status.textContent = "Changing your password…";
    try {
      const response = await fetch("/api/v1/profile/password", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          current_password: current.value,
          new_password: next.value,
          confirm_password: confirm.value,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Password change failed");
      status.textContent = "Password updated. Sign in again with your new password.";
      window.location.replace("/auth/login");
    } catch (error) {
      status.textContent = error.message;
    } finally {
      current.value = "";
      next.value = "";
      confirm.value = "";
      button.disabled = false;
    }
  });
  void loadProfile();
})();
