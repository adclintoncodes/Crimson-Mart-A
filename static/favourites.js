/* Favourite (heart) buttons on product cards. Submits the toggle form with fetch
   and updates the heart without reloading the page. Without JavaScript the form
   still works as a normal POST and redirect. */
   // Written with the help of Claude Code (an AI tool).

// Switch a heart button between the filled (favourited) and outline states
function setHeart(button, favourited) {
  button.classList.toggle("active", favourited);
  // Keep the state readable by screen readers
  button.setAttribute("aria-pressed", favourited ? "true" : "false");
  button.setAttribute("aria-label", favourited ? "Remove from favourites" : "Add to favourites");

  const icon = button.querySelector("i");
  icon.classList.toggle("bi-heart-fill", favourited);
  icon.classList.toggle("bi-heart", !favourited);

  if (favourited) {
    button.classList.remove("pop");
    void button.offsetWidth; // Force a reflow so the pop animation replays on repeat clicks
    button.classList.add("pop");
  }
}

// On the Favourites page, fade out and remove the card that was just unfavourited
function removeFromFavouritesPage(form) {
  const grid = document.querySelector("[data-favourites-grid]");
  // The grid column holding this card, if any
  const column = grid && form.closest("[data-favourites-grid] > *");
  if (!column) return; // Not on the Favourites page

  column.classList.add("fav-removing");
  // Remove the card once the fade transition (0.25s in styles.css) has finished
  setTimeout(() => {
    column.remove();
    // Show the empty message after the last card is gone
    if (!grid.children.length) {
      document.querySelector("[data-favourites-empty]").hidden = false;
    }
  }, 250);
}

// One delegated listener handles every favourite form on the page
document.addEventListener("submit", async (event) => {
  const form = event.target.closest(".fav-form");
  if (!form) return;
  event.preventDefault(); // Handle the toggle here instead of a full page submit

  // Busy flag ignores double clicks while a request is still pending
  if (form.dataset.busy) return;
  form.dataset.busy = "1";

  try {
    const res = await fetch(form.action, {
      method: "POST",
      // Ask the server for JSON instead of the usual redirect
      headers: { Accept: "application/json" },
    });

    // A redirect means the user is not logged in, so send them to the Sign In page
    if (res.redirected) {
      window.location.href = res.url;
      return;
    }

    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    // Update every heart for this item, since it can appear more than once on a page
    document
      .querySelectorAll(`.fav-btn[data-item-id="${data.item_id}"]`)
      .forEach((button) => setHeart(button, data.favourited));

    // Unfavourited items drop off the Favourites page
    if (!data.favourited) removeFromFavouritesPage(form);
  } catch (err) {
    console.error("Could not update favourite:", err);
  } finally {
    delete form.dataset.busy; // Allow the next click
  }
});
