import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Search,
  Sparkles,
  Leaf,
  IndianRupee,
  UtensilsCrossed,
  Flame,
  Coffee,
  Soup,
  Salad,
  IceCream,
  Fish,
  Loader2,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import RestaurantCard from "../components/RestaurantCard";
import DishCard from "../components/DishCard";
import LiveCart from "../components/LiveCart";
import { useApp } from "../context/AppContext";
import { fetchRestaurantMenu, fetchRestaurants } from "../services/api";

const CITIES = [
  "All Cities",
  "Bengaluru",
  "Chennai",
  "Delhi",
  "Hyderabad",
  "Mumbai",
  "Pune",
];

const CUISINE_CATEGORIES = [
  { id: "All", label: "All Cuisines", icon: UtensilsCrossed },
  { id: "North Indian", label: "North Indian", icon: Flame },
  { id: "South Indian", label: "South Indian", icon: Coffee },
  { id: "Biryani", label: "Biryani", icon: Flame },
  { id: "Chinese", label: "Chinese", icon: Soup },
  { id: "Street Food", label: "Street Food", icon: UtensilsCrossed },
  { id: "Healthy", label: "Healthy", icon: Salad },
  { id: "Seafood", label: "Seafood", icon: Fish },
  { id: "Desserts", label: "Desserts", icon: IceCream },
];

const PRICE_OPTIONS = [
  { value: "", label: "Any Price" },
  { value: "250", label: "Under ₹250" },
  { value: "400", label: "Under ₹400" },
  { value: "600", label: "Under ₹600" },
];

export default function Discover() {
  const {
    user,
    cart,
    addToCart,
    updateCartQty,
    removeFromCart,
    emptyCart,
    submitOrder,
  } = useApp();
  const navigate = useNavigate();

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCity, setSelectedCity] = useState(
    user?.profile?.city || "All Cities"
  );
  const [selectedCuisine, setSelectedCuisine] = useState("All");
  const [vegOnly, setVegOnly] = useState(false);
  const [jainOnly, setJainOnly] = useState(false);
  const [openOnly, setOpenOnly] = useState(false);
  const [maxPrice, setMaxPrice] = useState("");
  const [page, setPage] = useState(1);

  const [restaurants, setRestaurants] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  // Selected restaurant menu view
  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menuDishes, setMenuDishes] = useState([]);
  const [menuLoading, setMenuLoading] = useState(false);
  const [cartFeedback, setCartFeedback] = useState({ type: "", text: "" });
  const [placingOrder, setPlacingOrder] = useState(false);

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setErrorMsg("");
      try {
        const data = await fetchRestaurants({
          city: selectedCity === "All Cities" ? undefined : selectedCity,
          cuisine: selectedCuisine === "All" ? undefined : selectedCuisine,
          veg_only: vegOnly || undefined,
          jain_only: jainOnly || undefined,
          is_open: openOnly ? true : undefined,
          max_price: maxPrice || undefined,
          search: searchQuery.trim() || undefined,
          page,
          page_size: 12,
        });
        if (active) {
          setRestaurants(data.items || []);
          setTotal(data.total || 0);
          setTotalPages(data.total_pages || 1);
        }
      } catch (err) {
        if (active) {
          setErrorMsg(err?.message || "Failed to load restaurants.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [
    selectedCity,
    selectedCuisine,
    vegOnly,
    jainOnly,
    openOnly,
    maxPrice,
    searchQuery,
    page,
  ]);

  const handleOpenMenu = async (restaurant) => {
    setSelectedRestaurant(restaurant);
    setMenuLoading(true);
    setCartFeedback({ type: "", text: "" });
    try {
      const data = await fetchRestaurantMenu(restaurant.id);
      setMenuDishes(data.items || []);
    } catch (err) {
      setCartFeedback({
        type: "error",
        text: err?.message || "Failed to load menu.",
      });
    } finally {
      setMenuLoading(false);
    }
  };

  const handleAddDish = async (dish) => {
    setCartFeedback({ type: "", text: "" });
    try {
      await addToCart(dish.id, 1);
      setCartFeedback({
        type: "success",
        text: `Added ${dish.name} to your cart.`,
      });
    } catch (err) {
      setCartFeedback({
        type: "error",
        text: err?.message || "Could not add dish to cart.",
      });
    }
  };

  const handlePlaceOrder = async (checkoutPayload = {}) => {
    setCartFeedback({ type: "", text: "" });
    setPlacingOrder(true);
    try {
      const order = await submitOrder(checkoutPayload);
      navigate("/orders", { state: { orderPlaced: true, placedOrder: order } });
    } catch (err) {
      setCartFeedback({
        type: "error",
        text: err?.message || "Could not place order.",
      });
    } finally {
      setPlacingOrder(false);
    }
  };

  if (selectedRestaurant) {
    return (
      <div>
        <div className="page-header">
          <div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedRestaurant(null)}
              style={{ marginBottom: "10px" }}
            >
              <ArrowLeft size={15} />
              <span>Back to Restaurants</span>
            </button>
            <h1 className="page-title">{selectedRestaurant.name}</h1>
            <p className="page-subtitle">
              {selectedRestaurant.cuisine} &middot; {selectedRestaurant.city}{" "}
              &middot; ★ {selectedRestaurant.rating} &middot;{" "}
              {selectedRestaurant.is_open ? "Open" : "Closed"}
            </p>
            <p
              style={{
                margin: "6px 0 0",
                fontSize: "0.86rem",
                color: "var(--color-text-muted)",
              }}
            >
              {selectedRestaurant.description}
            </p>
          </div>
        </div>

        {cartFeedback.text && (
          <div
            className={
              cartFeedback.type === "error" ? "alert-error" : "alert-success"
            }
            role={cartFeedback.type === "error" ? "alert" : "status"}
          >
            {cartFeedback.text}
          </div>
        )}

        <div className="genie-workspace">
          <div className="card">
            <h2 className="section-title">
              Menu ({menuDishes.length} dishes)
            </h2>
            {menuLoading ? (
              <div className="empty-state">
                <div className="empty-state-icon">
                  <Loader2 size={22} />
                </div>
                <h3>Loading menu...</h3>
              </div>
            ) : menuDishes.length === 0 ? (
              <div className="empty-state">
                <h3>No dishes available</h3>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                {menuDishes.map((dish) => (
                  <DishCard
                    key={dish.id}
                    dish={dish}
                    onAdd={handleAddDish}
                    disabled={!selectedRestaurant.is_open}
                  />
                ))}
              </div>
            )}
          </div>

          <div>
            <LiveCart
              cart={cart}
              onUpdateQuantity={updateCartQty}
              onRemoveItem={removeFromCart}
              onClearCart={emptyCart}
              onPlaceOrder={handlePlaceOrder}
              placingOrder={placingOrder}
            />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      {/* Hero Section */}
      <section className="hero-card">
        <div>
          <span
            className="badge"
            style={{
              background: "rgba(255, 184, 77, 0.18)",
              color: "#FFB84D",
              marginBottom: "10px",
            }}
          >
            Your food. Your preferences. Your AI.
          </span>
          <h1 className="hero-title">Discover meals tailored to your diet</h1>
          <p className="hero-subtitle">
            Browse {total} restaurants across 6 cities with real dietary and
            allergen safety checks.
          </p>
        </div>

        <Link to="/genie" className="btn btn-fresh">
          <Sparkles size={17} />
          <span>Open Genie AI</span>
        </Link>
      </section>

      {/* Search & City Bar */}
      <div className="search-bar-row">
        <div className="input-wrapper" style={{ flex: 1 }}>
          <Search size={17} className="input-icon-left" />
          <input
            type="text"
            className="input input-with-icon"
            placeholder="Search restaurants, cuisines, or dishes..."
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setPage(1);
            }}
            aria-label="Search restaurants and food"
          />
        </div>
        <select
          className="input"
          value={selectedCity}
          onChange={(e) => {
            setSelectedCity(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by city"
          style={{ width: "auto", minWidth: "160px" }}
        >
          {CITIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {/* Cuisine Category Cards */}
      <div className="cuisine-grid" aria-label="Cuisine categories">
        {CUISINE_CATEGORIES.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`cuisine-card${selectedCuisine === id ? " active" : ""}`}
            onClick={() => {
              setSelectedCuisine(id);
              setPage(1);
            }}
          >
            <Icon size={17} />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* Dietary & Budget Filter Controls */}
      <div className="filter-bar">
        <div style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
          <button
            type="button"
            className={`chip${vegOnly ? " active" : ""}`}
            onClick={() => {
              setVegOnly((prev) => !prev);
              setPage(1);
            }}
          >
            <Leaf size={14} />
            <span>Vegetarian Only</span>
          </button>

          <button
            type="button"
            className={`chip${jainOnly ? " active" : ""}`}
            onClick={() => {
              setJainOnly((prev) => !prev);
              setPage(1);
            }}
          >
            <Leaf size={14} />
            <span>Jain Friendly</span>
          </button>

          <button
            type="button"
            className={`chip${openOnly ? " active" : ""}`}
            onClick={() => {
              setOpenOnly((prev) => !prev);
              setPage(1);
            }}
          >
            <span>Open Now</span>
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <IndianRupee size={15} color="var(--color-text-muted)" />
          <select
            className="input"
            value={maxPrice}
            onChange={(e) => {
              setMaxPrice(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by price"
            style={{ width: "auto", minWidth: "155px", padding: "7px 12px" }}
          >
            {PRICE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {errorMsg && (
        <div className="alert-error" role="alert">
          {errorMsg}
        </div>
      )}

      {/* Restaurant Listing */}
      {loading ? (
        <div className="empty-state">
          <div className="empty-state-icon">
            <Loader2 size={22} />
          </div>
          <h3>Loading restaurants...</h3>
          <p>Fetching restaurants from the Twiggy Commerce API.</p>
        </div>
      ) : restaurants.length === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon">
            <UtensilsCrossed size={22} />
          </div>
          <h3>No matching restaurants found</h3>
          <p>Try clearing one of your cuisine, city, or dietary filters.</p>
        </div>
      ) : (
        <>
          <div className="grid-cards">
            {restaurants.map((restaurant) => (
              <RestaurantCard
                key={restaurant.id}
                restaurant={restaurant}
                onSelect={handleOpenMenu}
              />
            ))}
          </div>

          {totalPages > 1 && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "12px",
                marginTop: "24px",
              }}
            >
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft size={15} />
                <span>Previous</span>
              </button>
              <span style={{ fontSize: "0.88rem", color: "var(--color-text-muted)" }}>
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                <span>Next</span>
                <ChevronRight size={15} />
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
