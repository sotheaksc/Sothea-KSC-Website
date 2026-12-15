/*
 * Homepage "Our process": previous and next buttons for the photo strip.
 * The strip also scrolls by swipe, trackpad or keyboard without this script.
 */
(function () {
  "use strict";

  var strip = document.getElementById("ps-strip");
  var prev = document.getElementById("ps-prev");
  var next = document.getElementById("ps-next");
  if (!strip || !prev || !next) return;

  function pageWidth() {
    // Scroll by the visible width, leaving one card of overlap for context.
    var card = strip.querySelector(".ps-card");
    var step = card ? card.getBoundingClientRect().width + 16 : 300;
    return Math.max(step, strip.clientWidth - step);
  }

  function update() {
    var max = strip.scrollWidth - strip.clientWidth - 2;
    prev.disabled = strip.scrollLeft <= 2;
    next.disabled = strip.scrollLeft >= max;
  }

  prev.addEventListener("click", function () {
    strip.scrollBy({ left: -pageWidth() });
  });

  next.addEventListener("click", function () {
    strip.scrollBy({ left: pageWidth() });
  });

  strip.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();
})();
