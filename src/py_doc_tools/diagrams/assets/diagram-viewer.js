(function () {
  "use strict";

  var MIN = 0.1;
  var MAX = 50;
  var STEP = 1.25;

  function makeButton(text, title, onClick) {
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    b.title = title;
    b.addEventListener("click", onClick);
    return b;
  }

  function wrap(host) {
    if (host.dataset.dvDone) {
      return;
    }
    host.dataset.dvDone = "1";

    var box = document.createElement("div");
    box.className = "dv";
    var bar = document.createElement("div");
    bar.className = "dv-bar";
    var view = document.createElement("div");
    view.className = "dv-view";
    var label = document.createElement("span");
    label.className = "dv-label";
    var hint = document.createElement("span");
    hint.className = "dv-hint";
    hint.textContent = "Glisser pour déplacer · Ctrl + molette pour zoomer";

    var zoom = 1;

    function setZoom(next, cx, cy) {
      next = Math.min(MAX, Math.max(MIN, next));
      var ratio = next / zoom;
      var px = view.scrollLeft + cx;
      var py = view.scrollTop + cy;
      zoom = next;
      host.style.width = zoom * 100 + "%";
      view.scrollLeft = px * ratio - cx;
      view.scrollTop = py * ratio - cy;
      label.textContent = Math.round(zoom * 100) + " %";
    }

    function zoomCenter(factor) {
      setZoom(zoom * factor, view.clientWidth / 2, view.clientHeight / 2);
    }

    bar.appendChild(
      makeButton("−", "Dézoomer", function () {
        zoomCenter(1 / STEP);
      })
    );
    bar.appendChild(label);
    bar.appendChild(
      makeButton("+", "Zoomer", function () {
        zoomCenter(STEP);
      })
    );
    bar.appendChild(
      makeButton("Ajuster", "Ajuster à la largeur", function () {
        setZoom(1, 0, 0);
        view.scrollLeft = 0;
        view.scrollTop = 0;
      })
    );
    bar.appendChild(
      makeButton("Plein écran", "Plein écran", function () {
        if (document.fullscreenElement) {
          document.exitFullscreen();
        } else if (box.requestFullscreen) {
          box.requestFullscreen();
        }
      })
    );
    bar.appendChild(hint);

    host.parentNode.insertBefore(box, host);
    box.appendChild(bar);
    box.appendChild(view);
    view.appendChild(host);
    label.textContent = "100 %";

    view.addEventListener(
      "wheel",
      function (event) {
        if (!event.ctrlKey && !event.altKey) {
          return;
        }
        event.preventDefault();
        var rect = view.getBoundingClientRect();
        var factor = event.deltaY < 0 ? STEP : 1 / STEP;
        setZoom(zoom * factor, event.clientX - rect.left, event.clientY - rect.top);
      },
      { passive: false }
    );

    var dragging = false;
    var startX = 0;
    var startY = 0;
    var startLeft = 0;
    var startTop = 0;

    view.addEventListener("mousedown", function (event) {
      dragging = true;
      startX = event.clientX;
      startY = event.clientY;
      startLeft = view.scrollLeft;
      startTop = view.scrollTop;
      view.classList.add("dv-drag");
    });
    window.addEventListener("mousemove", function (event) {
      if (!dragging) {
        return;
      }
      view.scrollLeft = startLeft - (event.clientX - startX);
      view.scrollTop = startTop - (event.clientY - startY);
    });
    window.addEventListener("mouseup", function () {
      dragging = false;
      view.classList.remove("dv-drag");
    });
  }

  function scan(root) {
    if (root.querySelectorAll) {
      root.querySelectorAll("div.mermaid").forEach(wrap);
    }
  }

  new MutationObserver(function (records) {
    records.forEach(function (record) {
      record.addedNodes.forEach(function (node) {
        if (node.nodeType !== 1) {
          return;
        }
        if (node.matches("div.mermaid")) {
          wrap(node);
        } else {
          scan(node);
        }
      });
    });
  }).observe(document.documentElement, { childList: true, subtree: true });

  scan(document);
})();
