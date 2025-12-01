const API_BASE = "http://localhost:8000";

function apiUrl(path) {
  return `${API_BASE}${path}`;
}

function getStoredToken() {
  return localStorage.getItem("dinexpress_token");
}

function getStoredUser() {
  try {
    const raw = localStorage.getItem("dinexpress_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function setStoredToken(token) {
  localStorage.setItem("dinexpress_token", token);
}

function setStoredUser(user) {
  localStorage.setItem("dinexpress_user", JSON.stringify(user));
}

function clearStoredUser() {
  localStorage.removeItem("dinexpress_user");
  localStorage.removeItem("dinexpress_token");
}

async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(apiUrl(path), {
    headers,
    ...options,
  });

  if (!res.ok) {
    let detail = "Request failed";
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {}
    throw new Error(detail);
  }

  try {
    return await res.json();
  } catch {
    return null;
  }
}

function initNavbar() {
  const user = getStoredUser();
  const userBadge = document.querySelector("[data-user-badge]");
  const authCta = document.querySelector("[data-auth-cta]");

  if (!userBadge || !authCta) return;

  if (user) {
    userBadge.textContent = `${user.name} � ${user.role}`;
    authCta.textContent = "Logout";
    authCta.onclick = (e) => {
      e.preventDefault();
      clearStoredUser();
      window.location.href = "index.html";
    };
  } else {
    userBadge.textContent = "Guest";
    authCta.textContent = "Login";
    authCta.href = "login.html";
  }
}

async function initHomePage() {
  const grid = document.querySelector("[data-restaurants-grid]");
  if (!grid) return;

  try {
    const restaurants = await apiRequest("/api/restaurants/");
    grid.innerHTML = "";

    restaurants.forEach((r) => {
      const card = document.createElement("article");
      card.className = "card";
      card.innerHTML = `
        <div class="card-title">${r.name}</div>
        <div class="card-meta">${r.location || "Location TBD"}</div>
        <div class="chip-row">
          <span class="chip">Smart ETA</span>
          <span class="chip">Instant booking</span>
        </div>
        <div class="card-footer">
          <span class="pill">Open for dine-in � Takeaway</span>
          <a class="btn btn-ghost" href="restaurant.html?restaurant_id=${
            r.id
          }">View</a>
        </div>
      `;
      grid.appendChild(card);
    });
  } catch (e) {
    grid.innerHTML = `<div class="helper-text">Failed to load restaurants: ${e.message}</div>`;
  }
}

function initAuthPage() {
  const form = document.querySelector("[data-auth-form]");
  if (!form) return;

  const modeToggle = document.querySelector("[data-auth-mode-toggle]");
  const titleEl = document.querySelector("[data-auth-title]");
  let mode = "login";

  function render() {
    titleEl.textContent =
      mode === "login" ? "Welcome back" : "Create your account";
    form.querySelector("[data-name-field]").style.display =
      mode === "signup" ? "block" : "none";
    modeToggle.textContent =
      mode === "login"
        ? "New to DineXpress? Sign up"
        : "Already have an account? Log in";
  }

  modeToggle.addEventListener("click", (e) => {
    e.preventDefault();
    mode = mode === "login" ? "signup" : "login";
    render();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData(form);
    const name = formData.get("name");
    const email = formData.get("email");
    const password = formData.get("password");

    try {
      let user, accessToken;
      if (mode === "signup") {
        user = await apiRequest("/api/auth/signup", {
          method: "POST",
          body: JSON.stringify({ name, email, password }),
        });
        // For signup, generate a token (ideally server would do this)
        // For now, prompt user to login after signup
        alert("Signup successful! Please log in.");
        mode = "login";
        render();
        return;
      } else {
        const resp = await apiRequest("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        user = resp.user;
        accessToken = resp.access_token;
      }

      setStoredUser(user);
      if (accessToken) setStoredToken(accessToken);
      window.location.href = "dashboard.html";
    } catch (err) {
      alert(err.message);
    }
  });

  render();
}

async function initDashboardPage() {
  const user = getStoredUser();
  const bookingList = document.querySelector("[data-bookings-list]");
  const header = document.querySelector("[data-dashboard-header]");
  if (!bookingList || !header) return;

  if (!user) {
    bookingList.innerHTML = `<div class="helper-text">Please log in to see your bookings.</div>`;
    return;
  }

  header.textContent = `Welcome, ${user.name}`;

  try {
    const bookings = await apiRequest(`/api/bookings/me?user_id=${user.id}`);
    if (!bookings.length) {
      bookingList.innerHTML = `<div class="helper-text">No bookings yet. Explore restaurants on the home page.</div>`;
      return;
    }

    bookingList.innerHTML = "";
    bookings.forEach((b) => {
      const card = document.createElement("article");
      card.className = "card-sm";

      const statusClass =
        b.status === "PAID" || b.status === "COMPLETED"
          ? "badge-status badge-status--paid"
          : b.status === "CANCELLED" || b.status === "REFUNDED"
          ? "badge-status badge-status--cancelled"
          : "badge-status badge-status--pending";

      const prep =
        b.prep_eta_minutes != null
          ? `${b.prep_eta_minutes} min prep`
          : "ETA pending";
      const travel =
        b.travel_eta_minutes != null
          ? `${b.travel_eta_minutes} min travel`
          : "Travel ETA";

      card.innerHTML = `
        <div class="card-sm-header">
          <span>Booking #${b.id}</span>
          <span class="${statusClass}">${b.status}</span>
        </div>
        <div class="helper-text" style="margin-top:0.25rem;">
          ${prep} � ${travel}
        </div>
        <div class="helper-text" style="margin-top:0.4rem;">
          Total: ${
            b.final_amount.toFixed ? b.final_amount.toFixed(2) : b.final_amount
          }
          � Mode: ${b.payment_mode}
        </div>
      `;

      bookingList.appendChild(card);
    });
  } catch (e) {
    bookingList.innerHTML = `<div class="helper-text">Failed to load bookings: ${e.message}</div>`;
  }
}

async function initRestaurantPage() {
  const params = new URLSearchParams(window.location.search);
  const restaurantId = params.get("restaurant_id");
  const menuGrid = document.querySelector("[data-menu-grid]");
  const form = document.querySelector("[data-booking-form]");

  if (!restaurantId || !menuGrid || !form) return;

  try {
    const restaurant = await apiRequest(`/api/restaurants/${restaurantId}`);
    const heading = document.querySelector("[data-restaurant-heading]");
    if (heading) heading.textContent = restaurant.name;

    const menu = await apiRequest(`/api/restaurants/${restaurantId}/menu`);
    menuGrid.innerHTML = "";
    menu.forEach((item) => {
      const card = document.createElement("article");
      card.className = "card";
      card.innerHTML = `
        <div class="card-title">${item.name}</div>
        <div class="card-meta">${item.description || "Chef's special"}</div>
        <div class="card-footer">
          <span class="pill">?${item.price}</span>
          <span class="helper-text">${item.prep_time_minutes} min prep</span>
        </div>
      `;
      menuGrid.appendChild(card);
    });
  } catch (e) {
    menuGrid.innerHTML = `<div class="helper-text">Failed to load menu: ${e.message}</div>`;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const user = getStoredUser();
    if (!user) {
      alert("Please log in first.");
      window.location.href = "login.html";
      return;
    }

    const formData = new FormData(form);
    const tableId = Number(formData.get("table_id"));
    const bookingTime = formData.get("booking_time");
    const paymentMode = formData.get("payment_mode");

    const itemId = Number(formData.get("menu_item_id"));
    const quantity = Number(formData.get("quantity"));

    try {
      const booking = await apiRequest("/api/bookings", {
        method: "POST",
        body: JSON.stringify({
          user_id: user.id,
          restaurant_id: Number(restaurantId),
          table_id: tableId,
          booking_time: bookingTime,
          payment_mode: paymentMode,
          origin: formData.get("origin") || null,
          destination: formData.get("destination") || null,
          items: [
            {
              menu_item_id: itemId,
              quantity,
            },
          ],
        }),
      });

      // Simulate full payment flow for demo purposes
      const payment = await apiRequest("/api/payments/session", {
        method: "POST",
        body: JSON.stringify({ booking_id: booking.id, mode: paymentMode }),
      });

      await apiRequest("/api/payment/callback", {
        method: "POST",
        body: JSON.stringify({ payment_id: payment.id, status: "PAID" }),
      });

      window.location.href = `booking.html?booking_id=${booking.id}`;
    } catch (err) {
      alert(err.message);
    }
  });
}

async function initBookingPage() {
  const params = new URLSearchParams(window.location.search);
  const bookingId = params.get("booking_id");
  const detailsEl = document.querySelector("[data-booking-details]");
  if (!bookingId || !detailsEl) return;

  try {
    const user = getStoredUser();
    if (!user) {
      detailsEl.innerHTML = `<div class="helper-text">Please log in first.</div>`;
      return;
    }

    const bookings = await apiRequest(`/api/bookings/me?user_id=${user.id}`);
    const booking = bookings.find((b) => String(b.id) === String(bookingId));
    if (!booking) {
      detailsEl.innerHTML = `<div class="helper-text">Booking not found.</div>`;
      return;
    }

    const prep =
      booking.prep_eta_minutes != null
        ? `${booking.prep_eta_minutes} min prep`
        : "ETA pending";
    const travel =
      booking.travel_eta_minutes != null
        ? `${booking.travel_eta_minutes} min travel`
        : "Travel ETA";

    detailsEl.innerHTML = `
      <div class="card-sm">
        <div class="card-sm-header">
          <span>Booking #${booking.id}</span>
          <span class="badge">${booking.payment_mode}</span>
        </div>
        <div class="helper-text" style="margin-top:0.4rem;">
          Final amount: ${booking.final_amount}
        </div>
        <div class="helper-text" style="margin-top:0.4rem;">
          ${prep} � ${travel}
        </div>
      </div>
    `;
  } catch (e) {
    detailsEl.innerHTML = `<div class="helper-text">Failed to load booking: ${e.message}</div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initNavbar();
  const page = document.body.dataset.page;

  switch (page) {
    case "home":
      initHomePage();
      break;
    case "auth":
      initAuthPage();
      break;
    case "dashboard":
      initDashboardPage();
      break;
    case "restaurant":
      initRestaurantPage();
      break;
    case "booking":
      initBookingPage();
      break;
    default:
      break;
  }
});

function requireRole(role) {
  const user = getStoredUser();
  if (!user || user.role !== role) {
    alert(`Please log in as ${role} to view this page.`);
    window.location.href = "login.html";
    return null;
  }
  return user;
}

async function initAdminPage() {
  const user = requireRole("ADMIN");
  if (!user) return;

  const revenueEl = document.getElementById("admin-revenue");
  const feeForm = document.getElementById("platform-fee-form");
  const feeInput = document.getElementById("platform_fee_percent");
  const restaurantsList = document.getElementById("admin-restaurants-list");
  const createForm = document.getElementById("admin-create-restaurant");

  if (revenueEl) {
    try {
      const rev = await apiRequest("/api/admin/revenue");
      revenueEl.textContent = `Total collected: ${rev.total_collected.toFixed(
        2
      )} � Platform: ${rev.total_platform_fee.toFixed(
        2
      )} � Restaurants: ${rev.total_restaurant_share.toFixed(2)}`;
    } catch (e) {
      revenueEl.textContent = `Failed to load revenue: ${e.message}`;
    }
  }

  if (feeForm && feeInput) {
    try {
      const cfg = await apiRequest("/api/admin/config/platform-fee");
      feeInput.value = cfg.platform_fee_percent;
    } catch (e) {
      // ignore; admin can still set a value
    }

    feeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const val = Number(feeInput.value);
        await apiRequest("/api/admin/config/platform-fee", {
          method: "PUT",
          body: JSON.stringify({ platform_fee_percent: val }),
        });
        alert("Platform fee updated.");
      } catch (err) {
        alert(err.message);
      }
    });
  }

  async function loadRestaurants() {
    if (!restaurantsList) return;
    try {
      const restaurants = await apiRequest("/api/admin/restaurants");
      if (!restaurants.length) {
        restaurantsList.innerHTML =
          '<div class="helper-text">No restaurants yet.</div>';
        return;
      }
      restaurantsList.innerHTML = "";
      restaurants.forEach((r) => {
        const card = document.createElement("article");
        card.className = "card-sm";
        card.innerHTML = `
          <div class="card-sm-header">
            <span>#${r.id} � ${r.name}</span>
            <span class="badge">${r.is_active ? "ACTIVE" : "INACTIVE"}</span>
          </div>
          <div class="helper-text">${r.location || "No location"}</div>
        `;
        restaurantsList.appendChild(card);
      });
    } catch (e) {
      restaurantsList.innerHTML = `<div class="helper-text">Failed to load restaurants: ${e.message}</div>`;
    }
  }

  if (createForm) {
    createForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(createForm);
      try {
        await apiRequest("/api/admin/restaurants", {
          method: "POST",
          body: JSON.stringify({
            name: formData.get("name"),
            location: formData.get("location") || null,
            description: formData.get("description") || null,
            owner_id: 2, // seeded owner user
          }),
        });
        createForm.reset();
        await loadRestaurants();
      } catch (err) {
        alert(err.message);
      }
    });
  }

  loadRestaurants();
}

async function initOwnerPage() {
  const user = requireRole("OWNER");
  if (!user) return;

  const restaurantForm = document.getElementById("owner-restaurant-form");
  const tablesEl = document.getElementById("owner-tables");
  const menuEl = document.getElementById("owner-menu");
  const ordersEl = document.getElementById("owner-orders");
  const tableForm = document.getElementById("owner-table-form");
  const menuForm = document.getElementById("owner-menu-form");

  let currentRestaurantId = null;

  async function loadTables() {
    if (!currentRestaurantId || !tablesEl) return;
    try {
      const nowIso = new Date().toISOString();
      const tables = await apiRequest(
        `/api/restaurants/${currentRestaurantId}/tables/availability?booking_time=${encodeURIComponent(
          nowIso
        )}`
      );
      if (!tables.length) {
        tablesEl.innerHTML =
          '<div class="helper-text">No active tables for this restaurant.</div>';
        return;
      }
      tablesEl.innerHTML = "";
      tables.forEach((t) => {
        const card = document.createElement("article");
        card.className = "card-sm";
        card.innerHTML = `
          <div class="card-sm-header">
            <span>Table #${t.id} � ${t.name}</span>
            <span class="badge">Cap ${t.capacity}</span>
          </div>
        `;
        tablesEl.appendChild(card);
      });
    } catch (e) {
      tablesEl.innerHTML = `<div class="helper-text">Failed to load tables: ${e.message}</div>`;
    }
  }

  async function loadMenu() {
    if (!currentRestaurantId || !menuEl) return;
    try {
      const items = await apiRequest(
        `/api/restaurants/${currentRestaurantId}/menu`
      );
      if (!items.length) {
        menuEl.innerHTML = '<div class="helper-text">No menu items yet.</div>';
        return;
      }
      menuEl.innerHTML = "";
      items.forEach((item) => {
        const card = document.createElement("article");
        card.className = "card-sm";
        card.innerHTML = `
          <div class="card-sm-header">
            <span>#${item.id} � ${item.name}</span>
            <span class="badge">?${item.price}</span>
          </div>
          <div class="helper-text">${item.prep_time_minutes} min prep</div>
        `;
        menuEl.appendChild(card);
      });
    } catch (e) {
      menuEl.innerHTML = `<div class="helper-text">Failed to load menu: ${e.message}</div>`;
    }
  }

  async function loadOrders() {
    if (!currentRestaurantId || !ordersEl) return;
    try {
      const bookings = await apiRequest(
        `/api/owner/bookings?restaurant_id=${currentRestaurantId}`
      );
      if (!bookings.length) {
        ordersEl.innerHTML = '<div class="helper-text">No bookings yet.</div>';
        return;
      }
      ordersEl.innerHTML = "";
      const statuses = [
        "PENDING",
        "PARTIALLY_PAID",
        "PAID",
        "IN_PREP",
        "READY",
        "COMPLETED",
        "CANCELLED",
        "REFUNDED",
      ];
      bookings.forEach((b) => {
        const card = document.createElement("article");
        card.className = "card-sm";

        const select = document.createElement("select");
        select.className = "field";
        statuses.forEach((s) => {
          const opt = document.createElement("option");
          opt.value = s;
          opt.textContent = s;
          if (s === b.status) opt.selected = true;
          select.appendChild(opt);
        });

        const btn = document.createElement("button");
        btn.className = "btn btn-primary";
        btn.textContent = "Update";
        btn.addEventListener("click", async () => {
          try {
            await apiRequest(`/api/bookings/${b.id}/status`, {
              method: "PATCH",
              body: JSON.stringify({ status: select.value }),
            });
            await loadOrders();
          } catch (err) {
            alert(err.message);
          }
        });

        card.innerHTML = `
          <div class="card-sm-header">
            <span>Booking #${b.id}</span>
            <span class="badge-status">${b.status}</span>
          </div>
          <div class="helper-text">Final amount: ${b.final_amount}</div>
        `;
        const actions = document.createElement("div");
        actions.style.marginTop = "0.5rem";
        actions.appendChild(select);
        actions.appendChild(btn);
        card.appendChild(actions);

        ordersEl.appendChild(card);
      });
    } catch (e) {
      ordersEl.innerHTML = `<div class="helper-text">Failed to load bookings: ${e.message}</div>`;
    }
  }

  if (restaurantForm) {
    restaurantForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const formData = new FormData(restaurantForm);
      currentRestaurantId = Number(formData.get("restaurant_id"));
      loadTables();
      loadMenu();
      loadOrders();
    });
  }

  if (tableForm) {
    tableForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!currentRestaurantId) {
        alert("Select a restaurant first.");
        return;
      }
      const formData = new FormData(tableForm);
      try {
        await apiRequest(
          `/api/owner/restaurants/${currentRestaurantId}/tables`,
          {
            method: "POST",
            body: JSON.stringify({
              name: formData.get("name"),
              capacity: Number(formData.get("capacity")),
            }),
          }
        );
        tableForm.reset();
        loadTables();
      } catch (err) {
        alert(err.message);
      }
    });
  }

  if (menuForm) {
    menuForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!currentRestaurantId) {
        alert("Select a restaurant first.");
        return;
      }
      const formData = new FormData(menuForm);
      try {
        await apiRequest(`/api/owner/restaurants/${currentRestaurantId}/menu`, {
          method: "POST",
          body: JSON.stringify({
            name: formData.get("name"),
            price: Number(formData.get("price")),
            prep_time_minutes: Number(formData.get("prep_time_minutes")),
            description: null,
          }),
        });
        menuForm.reset();
        loadMenu();
      } catch (err) {
        alert(err.message);
      }
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const page = document.body.dataset.page;
  if (page === "admin") initAdminPage();
  if (page === "owner") initOwnerPage();
});
