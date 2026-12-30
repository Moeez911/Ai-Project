// The pear on the home page moves while the mouse moves around it (Member C)
//
// Each movement is a spring. A spring has a place (now), a place it wants to be (goal) and a speed.
// The mouse changes the goals, and the springs follow. When they all rest, we stop drawing.

const pear = document.querySelector(".pear");

if (matchMedia("(prefers-reduced-motion: no-preference)").matches) {
  const spring = (stiffness, friction) => ({ now: 0, goal: 0, speed: 0, stiffness, friction });
  const lean = spring(90, 7);      // degrees, to the left or right
  const stretch = spring(170, 9);  // 0.1 is 10% taller and 10% thinner
  const leaf = spring(110, 4);     // degrees. Little friction, so it swings for a while
  const lookX = spring(220, 24);
  const lookY = spring(220, 24);
  const springs = [lean, stretch, leaf, lookX, lookY];

  const all = pear.querySelector(".pear-all");
  const leafShape = pear.querySelector(".pear-leaf");
  const face = pear.querySelector(".pear-face");
  const limit = (number, most) => Math.max(-most, Math.min(most, number));

  let frame = 0;
  let before = 0;       // the time of the last drawing
  let lastAngle = null; // where the mouse was around the pear
  let rest = 0;

  function draw(time) {
    const seconds = Math.min((time - before) / 1000, 0.03); // after a pause, don't jump
    before = time;
    for (const one of springs) {
      one.speed += ((one.goal - one.now) * one.stiffness - one.speed * one.friction) * seconds;
      one.now += one.speed * seconds;
    }
    // It stands on its bottom (60, 145) and the leaf hangs on the stem (63, 22).
    all.setAttribute("transform", `translate(60 145) rotate(${lean.now}) scale(${1 - stretch.now} ${1 + stretch.now}) translate(-60 -145)`);
    leafShape.setAttribute("transform", `rotate(${leaf.now} 63 22)`);
    face.setAttribute("transform", `translate(${lookX.now} ${lookY.now})`);
    const moving = springs.some((one) => Math.abs(one.speed) > 0.01 || Math.abs(one.goal - one.now) > 0.005);
    frame = moving ? requestAnimationFrame(draw) : 0;
  }

  function wake() {
    if (frame) return;
    before = performance.now();
    frame = requestAnimationFrame(draw);
  }

  function lookAt(x, y) {
    lookX.goal = limit(x / 25, 9);
    lookY.goal = limit(y / 25, 7);
  }

  function standStill() {
    lean.goal = stretch.goal = 0;
    lastAngle = null;
    wake();
  }

  document.addEventListener("pointermove", (event) => {
    const box = pear.getBoundingClientRect();
    const x = event.clientX - (box.left + box.width / 2);
    const y = event.clientY - (box.top + box.height * 0.6);
    lookAt(x, y);
    lean.goal = limit(x / 28, 12);
    stretch.goal = limit(-y / 2500, 0.07); // tall when the mouse is above, flat when it is below

    // Going around the pear blows against the leaf.
    const angle = Math.atan2(y, x);
    if (lastAngle !== null) {
      const turned = Math.atan2(Math.sin(angle - lastAngle), Math.cos(angle - lastAngle)); // the short way round
      leaf.speed = limit(leaf.speed + turned * 160, 320);
    }
    lastAngle = angle;

    // The mouse stopped: stand up straight again. The eyes keep looking.
    clearTimeout(rest);
    rest = setTimeout(standStill, 900);
    wake();
  });

  // The mouse left the window.
  document.documentElement.addEventListener("pointerleave", () => {
    lookAt(0, 0);
    standStill();
  });

  // A click or a tap on the pear makes it bounce.
  pear.addEventListener("pointerdown", () => {
    stretch.speed = -2.2;
    leaf.speed = 300;
    wake();
  });

  // While you type, it looks down at your words.
  document.querySelector(".search-box input").addEventListener("input", () => {
    lookAt(0, 200);
    wake();
  });
}
