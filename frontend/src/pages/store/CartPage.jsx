import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import ErrorMessage from "../../components/ErrorMessage";
import FormField from "../../components/FormField";
import Spinner from "../../components/Spinner";
import PriceBlock from "../../components/store/PriceBlock";
import ProductImage from "../../components/store/ProductImage";
import { useAuth } from "../../context/AuthContext";
import { MAX_LINE_QTY, useCart } from "../../context/CartContext";
import { useToast } from "../../context/ToastContext";
import { useFetch } from "../../hooks/useFetch";
import { paymentService } from "../../services/paymentService";
import { loadRazorpay } from "../../utils/razorpay";
import { productService } from "../../services/productService";
import { formatCurrency } from "../../utils/format";
import "./Checkout.css";

const STATES = [
  "Andaman and Nicobar Islands",
  "Andhra Pradesh",
  "Arunachal Pradesh",
  "Assam",
  "Bihar",
  "Chandigarh",
  "Chhattisgarh",
  "Dadra and Nagar Haveli and Daman and Diu",
  "Delhi",
  "Goa",
  "Gujarat",
  "Haryana",
  "Himachal Pradesh",
  "Jammu and Kashmir",
  "Jharkhand",
  "Karnataka",
  "Kerala",
  "Ladakh",
  "Lakshadweep",
  "Madhya Pradesh",
  "Maharashtra",
  "Manipur",
  "Meghalaya",
  "Mizoram",
  "Nagaland",
  "Odisha",
  "Puducherry",
  "Punjab",
  "Rajasthan",
  "Sikkim",
  "Tamil Nadu",
  "Telangana",
  "Tripura",
  "Uttar Pradesh",
  "Uttarakhand",
  "West Bengal",
];

export default function CartPage() {
  const { items, setQty, remove, clear } = useCart();
  const { user, booting } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const submitLock = useRef(false);
  const checkoutAttempt = useRef(null);

  const [paymentMethod, setPaymentMethod] = useState("cod");
  const [paymentNotice, setPaymentNotice] = useState("");
  const [pendingCheckout, setPendingCheckout] = useState(false);
  const [address, setAddress] = useState({
    fullName: user?.name || "",
    phone: "",
    house: "",
    area: "",
    landmark: "",
    city: "",
    state: "",
    pinCode: "",
  });

  const [errors, setErrors] = useState({});
  const [placing, setPlacing] = useState(false);
  const [orderError, setOrderError] = useState(null);

  const ids = items.map((i) => i.id);

  const {
    data: lines,
    loading,
    error,
    reload,
  } = useFetch(async (signal) => {
    const results = await Promise.allSettled(
      ids.map((id) => productService.get(id, signal))
    );

    return results.map((r, index) => ({
      id: ids[index],
      product: r.status === "fulfilled" ? r.value : null,
    }));
  }, [ids.join(",")]);

  const setField = (key) => (event) => {
    const value = event.target.value;

    setAddress((previous) => ({
      ...previous,
      [key]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [key]: "",
      general: "",
    }));
  };

  if (items.length === 0) {
    return (
      <div className="tn-empty-cart">
        <div className="tn-empty-icon">🛒</div>
        <h2>Your cart is empty</h2>
        <p>Discover amazing products and start shopping.</p>

        <Link className="btn btn-primary" to="/products">
          Explore products
        </Link>
      </div>
    );
  }

  if (loading && !lines) {
    return <Spinner label="Loading your cart..." />;
  }

  const rows = items.map((item) => ({
    ...item,
    product:
      lines?.find((line) => line.id === item.id)?.product ||
      null,
  }));

  const problems = rows.filter(
    (row) => !row.product || row.product.quantity < row.qty
  );

  const itemCount = items.reduce(
    (total, item) => total + item.qty,
    0
  );

  const subtotal = rows.reduce(
    (total, row) =>
      total + (row.product ? row.product.price * row.qty : 0),
    0
  );

  const delivery = 0;
  const total = subtotal + delivery;

  function buildShippingAddress() {
    return [
      address.fullName.trim(),
      `Phone: ${address.phone.trim()}`,
      address.house.trim(),
      address.area.trim(),
      address.landmark.trim()
        ? `Landmark: ${address.landmark.trim()}`
        : "",
      address.city.trim(),
      address.state,
      address.pinCode.trim(),
      "India",
    ]
      .filter(Boolean)
      .join(", ");
  }

  function validateAddress() {
    const found = {};

    if (address.fullName.trim().length < 2) {
      found.fullName = "Enter your full name";
    }

    if (!/^[6-9]\d{9}$/.test(address.phone.trim())) {
      found.phone = "Enter a valid 10-digit mobile number";
    }

    if (address.house.trim().length < 3) {
      found.house = "Enter your house or building address";
    }

    if (address.area.trim().length < 2) {
      found.area = "Enter your street or area";
    }

    if (address.city.trim().length < 2) {
      found.city = "Enter your city";
    }

    if (!STATES.includes(address.state)) {
      found.state = "Select your state";
    }

    if (!/^[1-9]\d{5}$/.test(address.pinCode.trim())) {
      found.pinCode = "Enter a valid 6-digit PIN code";
    }

    if (buildShippingAddress().length > 500) {
      found.general = "Delivery address is too long.";
    }

    return found;
  }


async function placeOrder(event) {
  event.preventDefault();

  if (submitLock.current || booting) return;

  if (!user) {
    navigate("/login", {
      state: { from: "/cart" },
    });
    return;
  }

  if (!checkoutAttempt.current) {
    if (loading || error || problems.length > 0) return;

    if (items.length > 20) {
      setErrors({
        general: "A maximum of 20 different products is allowed per order.",
      });
      return;
    }

    const found = validateAddress();
    setErrors(found);

    if (Object.keys(found).length > 0) return;
  }

  setOrderError(null);
  setPaymentNotice("");

  submitLock.current = true;
  setPlacing(true);

  try {
    // Load payment SDK before reserving stock
    const method =
      checkoutAttempt.current?.body.payment_method ||
      paymentMethod;

    const Razorpay =
      method === "razorpay"
        ? await loadRazorpay()
        : null;

    // Reuse the same checkout request on retry
    if (!checkoutAttempt.current) {
      checkoutAttempt.current = {
        userId: user.id,
        body: {
          shipping_address: buildShippingAddress(),
          items: items.map((item) => ({
            product_id: item.id,
            quantity: item.qty,
          })),
          payment_method: paymentMethod,
          idempotency_key: crypto.randomUUID(),
        },
      };
    }

    if (checkoutAttempt.current.userId !== user.id) {
      throw new Error(
        "Checkout belongs to another account. Contact support."
      );
    }

    setPendingCheckout(true);

    const checkout = await paymentService.checkout(
      checkoutAttempt.current.body
    );

    const payment = checkout.payment;

    function completeOrder(message) {
      checkoutAttempt.current = null;
      setPendingCheckout(false);
      clear();
      toast.success(message);
      navigate("/orders");
    }

    // Cash on Delivery
    if (payment.payment_method === "cod") {
      completeOrder(
        `Order #${checkout.order_id} placed successfully!`
      );
      return;
    }

    // Payment may already have been confirmed by webhook
    if (payment.payment_status === "paid") {
      completeOrder(
        `Payment successful! Order #${checkout.order_id} confirmed.`
      );
      return;
    }

    if (
      !checkout.razorpay_key_id?.startsWith("rzp_test_") ||
      !payment.razorpay_order_id
    ) {
      throw new Error(
        "Test payment gateway is not ready. Please contact support."
      );
    }

    // Open Razorpay payment popup
    const result = await new Promise((resolve, reject) => {
      let verifying = false;

      const razorpay = new Razorpay({
        key: checkout.razorpay_key_id,
        amount: checkout.amount_paise,
        currency: "INR",

        name: "TechNest",
        description: `Payment for Order #${checkout.order_id}`,

        order_id: payment.razorpay_order_id,

        prefill: {
          name: address.fullName,
          email: user.email || "",
          contact: address.phone,
        },

        theme: {
          color: "#2563eb",
        },

        handler: async (response) => {
          verifying = true;

          try {
            const verified = await paymentService.verify({
              payment_id: payment.id,
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            });

            if (verified.payment.payment_status !== "paid") {
              throw new Error(
                "Payment confirmation is pending."
              );
            }

            resolve(verified);
          } catch (err) {
            reject(err);
          }
        },

        modal: {
          ondismiss: () => {
            if (!verifying) resolve(null);
          },
        },
      });

      razorpay.on("payment.failed", () => {
        setPaymentNotice(
          "Payment attempt failed. You can retry inside the payment window."
        );
      });

      razorpay.open();
    });

    if (result === null) {
      setPaymentNotice(
        `Payment window closed. Order #${checkout.order_id} is reserved. Retry the same checkout to continue.`
      );
      return;
    }

    completeOrder(
      `Payment successful! Order #${result.order_id} confirmed.`
    );

  } catch (err) {
    setOrderError(err);

    // Keep the same checkout key after an uncertain response.
    // Do not create a second order automatically.
    if (checkoutAttempt.current) {
      setPaymentNotice(
        "Checkout is incomplete. Retry the same checkout or contact support if the problem continues."
      );
    }

  } finally {
    submitLock.current = false;
    setPlacing(false);
  }
}


  return (
    <div className="tn-checkout">
      <header className="tn-checkout-header">
        <div>
          <span className="tn-eyebrow">
            TECHNEST SHOPPING
          </span>

          <h1>Shopping Cart & Checkout</h1>

          <p>
            Review your products and enter delivery details.
          </p>
        </div>

        <span className="tn-secure">
          🔒 Secure checkout
        </span>
      </header>

      <div className="tn-checkout-steps">
        <div className="tn-step completed">
          <span>✓</span> Shopping Cart
        </div>

        <div className="tn-step-line" />

        <div className="tn-step active">
          <span>2</span> Delivery
        </div>

        <div className="tn-step-line" />

        <div className="tn-step">
          <span>3</span> Confirmation
        </div>
      </div>

      <ErrorMessage error={error} onRetry={reload} />

      <form
        className="tn-checkout-grid"
        onSubmit={placeOrder}
        noValidate
      >
        <div className="tn-checkout-main">
          <section className="tn-panel">
            <div className="tn-section-heading">
              <div>
                <h2>🛒 Your Cart</h2>
                <p>{itemCount} items in your cart</p>
              </div>

              <Link
                className="tn-continue-link"
                to="/products"
              >
                Continue shopping →
              </Link>
            </div>

            {rows.map(({ id, qty, product }) => (
              <div className="tn-cart-product" key={id}>
                {product ? (
                  <>
                    <Link
                      to={`/product/${id}`}
                      className="tn-product-image"
                    >
                      <ProductImage
                        product={product}
                        size="thumb"
                      />
                    </Link>

                    <div className="tn-product-info">
                      <Link
                        to={`/product/${id}`}
                        className="tn-product-name"
                      >
                        {product.name}
                      </Link>

                      <PriceBlock product={product} />

                      {product.quantity <= 0 ? (
                        <span className="tn-stock-error">
                          Out of stock
                        </span>
                      ) : product.quantity < qty ? (
                        <span className="tn-stock-error">
                          Only {product.quantity} available
                        </span>
                      ) : (
                        <span className="tn-stock-success">
                          ✓ In stock
                        </span>
                      )}
                    </div>

                    <div className="tn-product-actions">
                      <select
                        value={qty}
                        disabled={placing || pendingCheckout}
                        aria-label={`Quantity for ${product.name}`}
                        onChange={(event) =>
                          setQty(id, Number(event.target.value))
                        }
                      >
                        {Array.from(
                          { length: MAX_LINE_QTY },
                          (_, i) => i + 1
                        ).map((number) => (
                          <option key={number} value={number}>
                            {number}
                          </option>
                        ))}
                      </select>

                      <strong>
                        {formatCurrency(product.price * qty)}
                      </strong>

                      <button
                        type="button"
                        className="tn-remove-btn"
                        disabled={placing || pendingCheckout}
                        onClick={() => remove(id)}
                      >
                        Remove
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="tn-product-info">
                    <p>Product unavailable or could not be loaded.</p>

                    <button
                      type="button"
                      className="tn-remove-btn"
                      disabled={placing || pendingCheckout}
                      onClick={() => remove(id)}
                    >
                      Remove product
                    </button>
                  </div>
                )}
              </div>
            ))}
          </section>

          <section className="tn-panel">
            <div className="tn-section-heading">
              <div>
                <h2>🚚 Delivery Address</h2>
                <p>Where should we deliver your order?</p>
              </div>
            </div>

            {!user && (
              <div className="tn-login-notice">
                Please sign in before placing your order.
                {" "}
                <Link
                  to="/login"
                  state={{ from: "/cart" }}
                >
                  Sign in
                </Link>
              </div>
            )}

            <fieldset
              className="tn-address-fieldset"
              disabled={placing || pendingCheckout}
            >
              <div className="tn-address-grid">
                <FormField
                  label="Full Name *"
                  error={errors.fullName}
                >
                  <input
                    value={address.fullName}
                    onChange={setField("fullName")}
                    placeholder="Enter full name"
                    autoComplete="name"
                    maxLength={100}
                  />
                </FormField>

                <FormField
                  label="Mobile Number *"
                  error={errors.phone}
                >
                  <input
                    type="tel"
                    inputMode="numeric"
                    value={address.phone}
                    onChange={setField("phone")}
                    placeholder="10-digit mobile number"
                    autoComplete="tel-national"
                    maxLength={10}
                  />
                </FormField>

                <div className="tn-full-width">
                  <FormField
                    label="House No. / Building *"
                    error={errors.house}
                  >
                    <input
                      value={address.house}
                      onChange={setField("house")}
                      placeholder="Flat, house number, building"
                      autoComplete="address-line1"
                      maxLength={100}
                    />
                  </FormField>
                </div>

                <div className="tn-full-width">
                  <FormField
                    label="Street / Area *"
                    error={errors.area}
                  >
                    <input
                      value={address.area}
                      onChange={setField("area")}
                      placeholder="Street, colony, locality"
                      autoComplete="address-line2"
                      maxLength={100}
                    />
                  </FormField>
                </div>

                <div className="tn-full-width">
                  <FormField label="Landmark (Optional)">
                    <input
                      value={address.landmark}
                      onChange={setField("landmark")}
                      placeholder="Nearby landmark"
                      maxLength={60}
                    />
                  </FormField>
                </div>

                <FormField
                  label="City *"
                  error={errors.city}
                >
                  <input
                    value={address.city}
                    onChange={setField("city")}
                    placeholder="Enter city"
                    autoComplete="address-level2"
                    maxLength={60}
                  />
                </FormField>

                <FormField
                  label="State *"
                  error={errors.state}
                >
                  <select
                    value={address.state}
                    onChange={setField("state")}
                    autoComplete="address-level1"
                  >
                    <option value="">Select state</option>

                    {STATES.map((state) => (
                      <option key={state} value={state}>
                        {state}
                      </option>
                    ))}
                  </select>
                </FormField>

                <FormField
                  label="PIN Code *"
                  error={errors.pinCode}
                >
                  <input
                    inputMode="numeric"
                    value={address.pinCode}
                    onChange={setField("pinCode")}
                    placeholder="6-digit PIN code"
                    autoComplete="postal-code"
                    maxLength={6}
                  />
                </FormField>

                <FormField label="Country">
                  <input value="India" readOnly />
                </FormField>
              </div>
            </fieldset>
          </section>


<section className="tn-panel">
  <div className="tn-section-heading">
    <div>
      <h2>💳 Payment Information</h2>
      <p>Select your preferred payment method</p>
    </div>
  </div>

  <label
    className={`tn-payment-option ${
      paymentMethod === "cod" ? "tn-payment-selected" : ""
    }`}
  >
    <input
      type="radio"
      name="paymentMethod"
      value="cod"
      checked={paymentMethod === "cod"}
      disabled={placing || pendingCheckout}
      onChange={() => setPaymentMethod("cod")}
    />

    <span className="tn-payment-icon">💵</span>

    <div>
      <strong>Cash on Delivery</strong>
      <p>Pay when your order arrives (Demo).</p>
    </div>
  </label>

  <label
    className={`tn-payment-option ${
      paymentMethod === "razorpay" ? "tn-payment-selected" : ""
    }`}
  >
    <input
      type="radio"
      name="paymentMethod"
      value="razorpay"
      checked={paymentMethod === "razorpay"}
      disabled={placing || pendingCheckout}
      onChange={() => setPaymentMethod("razorpay")}
    />

    <span className="tn-payment-icon">💳</span>

    <div>
      <strong>Online Payment – Razorpay</strong>
      <p>UPI, Credit Card, Debit Card and Net Banking</p>
      <span className="tn-test-mode">TEST MODE</span>
    </div>
  </label>

  {paymentNotice && (
    <div className="tn-payment-notice" role="status">
      {paymentNotice}
    </div>
  )}
</section>
        </div>

        <aside className="tn-order-summary">
          <section className="tn-panel tn-summary-panel">
            <h2>Order Summary</h2>

            <div className="tn-summary-divider" />

            <div className="tn-summary-row">
              <span>Subtotal ({itemCount} items)</span>
              <strong>{formatCurrency(subtotal)}</strong>
            </div>

            <div className="tn-summary-row">
              <span>Delivery charges</span>
              <strong className="tn-free">FREE</strong>
            </div>

            <div className="tn-summary-divider" />

            <div className="tn-summary-row tn-total-row">
              <strong>Total Amount</strong>
              <strong>{formatCurrency(total)}</strong>
            </div>

            {errors.general && (
              <div className="alert alert-error">
                {errors.general}
              </div>
            )}

            {orderError && (
              <div className="alert alert-error" role="alert">
                {orderError.message}

                {Array.isArray(orderError.details?.items) && (
                  <ul className="bullets">
                    {orderError.details.items.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {problems.length > 0 && (
              <p className="tn-stock-error">
                Update unavailable products before checkout.
              </p>
            )}


<button
  type="submit"
  className="tn-place-order"
  disabled={
    placing ||
    booting ||
    (!pendingCheckout &&
      (loading || Boolean(error) || problems.length > 0))
  }
>
  {placing
    ? "Processing checkout..."
    : !user
    ? "Sign in to Place Order"
    : pendingCheckout
    ? "Retry Checkout"
    : paymentMethod === "razorpay"
    ? "Proceed to Payment →"
    : "Place Order →"}
</button>


            <div className="tn-demo-note">
              This is a demo transaction. No real payment
              is collected. Final prices and stock are
              validated by the server.
            </div>
          </section>

          <section className="tn-panel tn-benefits">
            <div>
              <span>🔒</span>
              <div>
                <strong>Protected Checkout</strong>
                <p>Authenticated order processing</p>
              </div>
            </div>

            <div>
              <span>📦</span>
              <div>
                <strong>Order Tracking</strong>
                <p>Track orders from your account</p>
              </div>
            </div>

            <div>
              <span>🤖</span>
              <div>
                <strong>AI Shopping Assistant</strong>
                <p>Get help with products and orders</p>
              </div>
            </div>
          </section>
        </aside>
      </form>
    </div>
  );
}
