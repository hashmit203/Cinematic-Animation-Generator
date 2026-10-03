const $ = (id) => document.getElementById(id);
const motionNames = JSON.parse($("previews").dataset.motions);
const themeToggle = $("theme-toggle");

const applyTheme = (theme, persist = false) => {
  const selectedTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = selectedTheme;
  themeToggle.checked = selectedTheme === "dark";
  themeToggle.setAttribute("aria-checked", String(themeToggle.checked));
  if (persist) {
    try {
      localStorage.setItem("stillmotion-theme", selectedTheme);
    } catch {}
  }
};

applyTheme(document.documentElement.dataset.theme);
themeToggle.addEventListener("change", () => {
  applyTheme(themeToggle.checked ? "dark" : "light", true);
});

const loadHistory = async () => {
  const res = await fetch("/api/history");
  const items = await res.json();
  const history = $("history");
  history.innerHTML = "";
  $("history-count").textContent = items.length;

  if (!items.length) {
    history.innerHTML = "<p>No generations yet.</p>";
    return;
  }

  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "history-item";
    const link = document.createElement("a");
    link.href = `/api/video/${encodeURIComponent(item.job_id)}`;
    link.target = "_blank";
    link.textContent = item.title || item.filename;
    const details = document.createElement("small");
    details.textContent = `${item.motion} • ${item.seconds}s • ${item.resolution}`;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "delete-history";
    remove.textContent = "Delete";
    remove.setAttribute("aria-label", `Delete ${item.title || item.filename}`);
    remove.onclick = async () => {
      if (!window.confirm(`Delete "${item.title || item.filename}" from recent history?`)) return;
      const response = await fetch(`/api/history/${encodeURIComponent(item.job_id)}`, { method: "DELETE" });
      if (response.ok) loadHistory();
    };
    row.append(link, details, remove);
    history.appendChild(row);
  });
};

const updateSceneOrder = () => {
  const scenes = Array.from($("previews").querySelectorAll(".image-motion"));
  scenes.forEach((scene, index) => {
    scene.querySelector(".scene-order").textContent = `0${index + 1}`;
    scene.querySelector(".motion-caption").textContent = `Image ${index + 1} motion`;
    scene.querySelector(".move-scene-up").disabled = index === 0;
    scene.querySelector(".move-scene-down").disabled = index === scenes.length - 1;
    scene.querySelector(".move-scene-up").setAttribute("aria-label", `Move image ${index + 1} earlier`);
    scene.querySelector(".move-scene-down").setAttribute("aria-label", `Move image ${index + 1} later`);
    scene.querySelector(".scene-transition").disabled = index === scenes.length - 1;
    const transitionCaption = scene.querySelector(".transition-caption");
    transitionCaption.textContent = index === scenes.length - 1 ? "Transition · Last image" : "Transition to next";
  });
  updateRuntime();
};

const updateRuntime = () => {
  const scenes = Array.from($("previews").querySelectorAll(".image-motion"));
  if (!scenes.length) {
    $("sequence-runtime").textContent = "Choose 2–5 images";
    return;
  }
  const duration = scenes.reduce((total, scene) => total + Number(scene.querySelector(".scene-duration").value), 0);
  const overlaps = scenes.slice(0, -1).reduce((total, scene) => {
    const [type, seconds] = scene.querySelector(".scene-transition").value.split("|");
    return total + (type === "crossfade" ? Number(seconds) : 0);
  }, 0);
  $("sequence-runtime").textContent = `${(duration - overlaps).toFixed(1)} sec`;
};

const moveScene = (scene, direction) => {
  if (direction < 0 && scene.previousElementSibling) {
    scene.parentElement.insertBefore(scene, scene.previousElementSibling);
  } else if (direction > 0 && scene.nextElementSibling) {
    scene.parentElement.insertBefore(scene.nextElementSibling, scene);
  }
  updateSceneOrder();
};

$("files").onchange = (e) => {
  const files = Array.from(e.target.files);
  const previews = $("previews");
  previews.replaceChildren();
  if (files.length > 5) {
    alert("Choose no more than 5 images");
    e.target.value = "";
    return;
  }
  const shuffledMotions = motionNames.slice();
  for (let index = shuffledMotions.length - 1; index > 0; index--) {
    const swapIndex = Math.floor(Math.random() * (index + 1));
    [shuffledMotions[index], shuffledMotions[swapIndex]] = [shuffledMotions[swapIndex], shuffledMotions[index]];
  }
  const selectedMotions = shuffledMotions.slice(0, files.length);
  files.forEach((file, index) => {
    const item = document.createElement("div");
    item.className = "image-motion";
    item.dataset.fileIndex = index;
    const topLine = document.createElement("div");
    topLine.className = "scene-topline";
    const order = document.createElement("span");
    order.className = "scene-order";
    const reorderControls = document.createElement("div");
    reorderControls.className = "reorder-controls";
    const moveUp = document.createElement("button");
    moveUp.type = "button";
    moveUp.className = "move-scene-up";
    moveUp.textContent = "↑";
    moveUp.setAttribute("aria-label", `Move image ${index + 1} earlier`);
    moveUp.onclick = () => moveScene(item, -1);
    const moveDown = document.createElement("button");
    moveDown.type = "button";
    moveDown.className = "move-scene-down";
    moveDown.textContent = "↓";
    moveDown.setAttribute("aria-label", `Move image ${index + 1} later`);
    moveDown.onclick = () => moveScene(item, 1);
    reorderControls.append(moveUp, moveDown);
    topLine.append(order, reorderControls);
    const image = document.createElement("img");
    image.src = URL.createObjectURL(file);
    image.alt = `Selected image ${index + 1}`;
    const label = document.createElement("label");
    label.className = "image-motion-label";
    const motionCaption = document.createElement("span");
    motionCaption.className = "motion-caption";
    motionCaption.textContent = `Image ${index + 1} motion`;
    const select = document.createElement("select");
    select.className = "image-motion-select";
    motionNames.forEach((motion) => {
      const option = document.createElement("option");
      option.value = motion;
      option.textContent = motion.replaceAll("_", " ");
      select.appendChild(option);
    });
    select.value = selectedMotions[index];
    label.append(motionCaption, select);
    const durationLabel = document.createElement("label");
    durationLabel.className = "scene-duration-label";
    const durationHeading = document.createElement("span");
    durationHeading.className = "scene-duration-heading";
    durationHeading.append("Scene duration ");
    const durationOutput = document.createElement("output");
    durationOutput.className = "scene-duration-output";
    durationOutput.value = "2.0 sec";
    durationHeading.appendChild(durationOutput);
    const durationInput = document.createElement("input");
    durationInput.type = "range";
    durationInput.className = "scene-duration";
    durationInput.min = "1";
    durationInput.max = "8";
    durationInput.step = "0.5";
    durationInput.value = String(Math.max(1, Math.round(5 / files.length * 2) / 2));
    durationOutput.value = `${Number(durationInput.value).toFixed(1)} sec`;
    durationInput.addEventListener("input", () => {
      durationOutput.value = `${Number(durationInput.value).toFixed(1)} sec`;
      updateRuntime();
    });
    durationLabel.append(durationHeading, durationInput);
    const transitionLabel = document.createElement("label");
    transitionLabel.className = "scene-transition-label transition-label";
    const transitionCaption = document.createElement("span");
    transitionCaption.className = "transition-caption";
    transitionCaption.textContent = "Transition to next";
    const transitionSelect = document.createElement("select");
    transitionSelect.className = "scene-transition";
    [
      ["cut|0", "Cut"],
      ["crossfade|0.3", "Crossfade · 0.3 sec"],
      ["crossfade|0.6", "Crossfade · 0.6 sec"],
      ["crossfade|1", "Crossfade · 1 sec"],
    ].forEach(([value, text]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = text;
      transitionSelect.appendChild(option);
    });
    transitionSelect.value = "crossfade|0.6";
    transitionSelect.addEventListener("change", updateRuntime);
    transitionLabel.append(transitionCaption, transitionSelect);
    item.append(topLine, image, label, durationLabel, transitionLabel);
    previews.appendChild(item);
  });
  updateSceneOrder();
};

$("go").onclick = async () => {
  const files = Array.from($("files").files);
  if (files.length < 2 || files.length > 5) {
    alert("Choose 2 to 5 images");
    return;
  }

  const fd = new FormData();
  const scenes = Array.from($("previews").querySelectorAll(".image-motion"));
  const orderedFiles = scenes.map((scene) => files[Number(scene.dataset.fileIndex)]);
  orderedFiles.forEach((file) => fd.append("images", file));
  const audioFile = $("audio").files[0];
  if (audioFile) fd.append("audio", audioFile);

  for (const key of ["intensity", "res"]) {
    fd.append(key, $(key).value);
  }
  fd.append("motions", JSON.stringify(scenes.map((scene) => scene.querySelector(".image-motion-select").value)));
  fd.append("durations", JSON.stringify(scenes.map((scene) => Number(scene.querySelector(".scene-duration").value))));
  fd.append("transitions", JSON.stringify(scenes.map((scene) => {
    const [type, duration] = scene.querySelector(".scene-transition").value.split("|");
    return { type, duration: Number(duration) };
  })));

  const caption = $("caption").value.trim();
  if (caption) fd.append("caption", caption);
  fd.append("caption_size", $("caption-size").value);
  fd.append("caption_placement", $("caption-placement").value);
  fd.append("caption_timing", $("caption-timing").value);

  $("go").disabled = true;
  $("progress-wrap").hidden = false;
  $("bar").hidden = false;
  $("out").hidden = true;
  $("dl").hidden = true;
  $("result-panel").hidden = true;

  const response = await fetch("/api/generate", { method: "POST", body: fd });
  const payload = await response.json();

  if (payload.error) {
    alert(payload.error);
    $("go").disabled = false;
    return;
  }

  const jobId = payload.job_id;
  const timer = setInterval(async () => {
    const statusResponse = await fetch(`/api/status/${jobId}`);
    const status = await statusResponse.json();
    $("bar").value = status.progress || 0;
    $("progress-percent").textContent = `${status.progress || 0}%`;

    if (status.status === "done") {
      clearInterval(timer);
      $("out").src = `/api/video/${jobId}`;
      $("dl").href = `/api/video/${jobId}`;
      $("result-panel").hidden = false;
      $("out").hidden = false;
      $("dl").hidden = false;
      $("progress-wrap").hidden = true;
      $("go").disabled = false;
      loadHistory();
    } else if (status.status === "error") {
      clearInterval(timer);
      $("progress-wrap").hidden = true;
      alert(status.error);
      $("go").disabled = false;
    }
  }, 700);
};

loadHistory();

$("intensity").addEventListener("input", (event) => {
  $("intensity-value").value = Number(event.target.value).toFixed(1);
});

$("intensity-value").value = Number($("intensity").value).toFixed(1);
