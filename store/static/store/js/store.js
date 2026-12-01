/* Balhastore storefront interactions */
(function () {
    "use strict";

    function csrfToken(form) {
        const input = form.querySelector("input[name='csrfmiddlewaretoken']");
        return input ? input.value : "";
    }

    function updateCartCount(count) {
        const badge = document.getElementById("cart-count");
        if (!badge) return;
        badge.textContent = count;
        badge.classList.remove("cart-badge-pop");
        // Force a reflow so the animation can be replayed.
        void badge.offsetWidth;
        badge.classList.add("cart-badge-pop");
    }

    function showToast(message) {
        const container = document.getElementById("toastContainer");
        if (!container || typeof bootstrap === "undefined") {
            return;
        }
        const el = document.createElement("div");
        el.className = "toast align-items-center border-0";
        el.setAttribute("role", "status");
        el.setAttribute("aria-live", "polite");

        const flex = document.createElement("div");
        flex.className = "d-flex";

        const body = document.createElement("div");
        body.className = "toast-body";
        body.textContent = message;

        const close = document.createElement("button");
        close.type = "button";
        close.className = "btn-close btn-close-white me-2 m-auto";
        close.setAttribute("data-bs-dismiss", "toast");
        close.setAttribute("aria-label", "Close");

        flex.appendChild(body);
        flex.appendChild(close);
        el.appendChild(flex);
        container.appendChild(el);

        const toast = new bootstrap.Toast(el, { delay: 2600 });
        toast.show();
        el.addEventListener("hidden.bs.toast", function () {
            el.remove();
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        // ---- Gallery thumbnails -------------------------------------------
        const mainImage = document.getElementById("galleryMain");
        document.querySelectorAll(".gallery-thumb").forEach(function (thumb) {
            thumb.addEventListener("click", function () {
                if (!mainImage) return;
                mainImage.src = thumb.dataset.src;
                document.querySelectorAll(".gallery-thumb").forEach(function (t) {
                    t.classList.remove("active");
                });
                thumb.classList.add("active");
            });
        });

        // ---- Color swatches / size pills ----------------------------------
        document.querySelectorAll(".swatch input, .size-pill input").forEach(function (input) {
            input.addEventListener("change", function () {
                document.querySelectorAll("input[name='" + input.name + "']").forEach(function (other) {
                    const label = other.closest("label");
                    if (label) label.classList.toggle("selected", other.checked);
                });
                const target = document.getElementById(input.name === "color" ? "selectedColor" : "selectedSize");
                if (target) target.textContent = "· " + input.value;
            });
        });

        // ---- Quantity steppers --------------------------------------------
        document.querySelectorAll(".qty-stepper").forEach(function (stepper) {
            const input = stepper.querySelector("input[type='number']");
            if (!input) return;

            stepper.querySelectorAll("[data-qty-action]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const min = parseInt(input.min || "1", 10);
                    const max = parseInt(input.max || "9999", 10);
                    let value = parseInt(input.value || "1", 10);
                    value += btn.dataset.qtyAction === "plus" ? 1 : -1;
                    input.value = Math.min(max, Math.max(min, value));
                    input.dispatchEvent(new Event("change", { bubbles: true }));
                });
            });

            // Cart lines update automatically when the quantity changes.
            const cartForm = stepper.closest("form.cart-qty-form");
            if (cartForm) {
                input.addEventListener("change", function () {
                    cartForm.submit();
                });
            }
        });

        // ---- AJAX add to cart ---------------------------------------------
        const addForm = document.getElementById("add-to-cart-form");
        if (addForm) {
            addForm.addEventListener("submit", function (event) {
                event.preventDefault();

                const errorBox = document.getElementById("cartErrors");
                const submitBtn = addForm.querySelector("button[type='submit']");
                if (errorBox) {
                    errorBox.classList.add("d-none");
                    errorBox.textContent = "";
                }
                if (submitBtn) submitBtn.disabled = true;

                fetch(addForm.action, {
                    method: "POST",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        "X-CSRFToken": csrfToken(addForm),
                        "Accept": "application/json",
                    },
                    body: new FormData(addForm),
                })
                    .then(function (response) {
                        return response.json().then(function (data) {
                            return { ok: response.ok, data: data };
                        });
                    })
                    .then(function (result) {
                        if (!result.ok || !result.data.ok) {
                            const errors = result.data.errors || ["Could not add to cart."];
                            if (errorBox) {
                                errorBox.textContent = errors.join(" ");
                                errorBox.classList.remove("d-none");
                            } else {
                                showToast(errors.join(" "));
                            }
                            return;
                        }
                        updateCartCount(result.data.cart_count);
                        showToast(result.data.message);
                    })
                    .catch(function () {
                        if (errorBox) {
                            errorBox.textContent = "Something went wrong. Please try again.";
                            errorBox.classList.remove("d-none");
                        }
                    })
                    .finally(function () {
                        if (submitBtn) submitBtn.disabled = false;
                    });
            });
        }

        // ---- Checkout delivery fee summary --------------------------------
        const summary = document.querySelector(".summary-card[data-subtotal]");
        if (summary) {
            const subtotal = parseFloat(summary.dataset.subtotal) || 0;
            const deliveryRadios = document.querySelectorAll("input[name='delivery_method']");
            const deliveryEl = document.getElementById("summaryDelivery");
            const totalEl = document.getElementById("summaryTotal");

            function refreshTotals() {
                const checked = document.querySelector("input[name='delivery_method']:checked");
                const baseFee = checked ? parseFloat(checked.dataset.fee) || 0 : 0;
                // Orders over $150 ship for free (same rule as the server).
                const fee = subtotal >= 150 ? 0 : baseFee;
                if (deliveryEl) deliveryEl.textContent = fee === 0 ? "Free" : "$" + fee.toFixed(2);
                if (totalEl) totalEl.textContent = "$" + (subtotal + fee).toFixed(2);
            }

            deliveryRadios.forEach(function (radio) {
                radio.addEventListener("change", refreshTotals);
            });
            refreshTotals();
        }

        // ---- Visa selection: make the next step clear ----------------------
        const orderLabel = document.getElementById("placeOrderLabel");
        const paymentRadios = document.querySelectorAll("input[name='payment_method']");

        function refreshPaymentLabel() {
            const checked = document.querySelector("input[name='payment_method']:checked");
            if (orderLabel && checked) {
                orderLabel.textContent = checked.value === "visa"
                    ? "Continue to secure payment"
                    : "Place order";
            }
        }

        paymentRadios.forEach(function (radio) {
            radio.addEventListener("change", refreshPaymentLabel);
        });
        refreshPaymentLabel();
    });
})();
