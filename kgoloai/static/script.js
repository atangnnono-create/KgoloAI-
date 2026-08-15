const API_URL = ""; // Same origin as Flask backend

// Signup
document.getElementById("signupForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const username = e.target.username.value;
  const password = e.target.password.value;

  try {
    const response = await fetch(`${API_URL}/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password })
    });

    const data = await response.json();
    alert(data.msg);
  } catch (err) {
    alert("Could not reach the server. Please try again.");
  }
});

// Login
document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const username = e.target.username.value;
  const password = e.target.password.value;

  try {
    const response = await fetch(`${API_URL}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password })
    });

    const data = await response.json();
    if (data.access_token) {
      localStorage.setItem("jwt", data.access_token);
      window.location.href = "/dashboard";
    } else {
      alert(data.msg || "Login failed");
    }
  } catch (err) {
    alert("Could not reach the server. Please try again.");
  }
});
