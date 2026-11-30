import { SIZE, EMPTY, BLACK, WHITE, createBoard, findWinningLine, chooseMove } from "./gomoku.js";

const boardElement = document.querySelector("#board");
const computerMode = document.querySelector("#mode-computer");
const localMode = document.querySelector("#mode-local");
const undoButton = document.querySelector("#undo");
const newGameButton = document.querySelector("#new-game");
const turnMarker = document.querySelector("#turn-marker");
const turnTitle = document.querySelector("#turn-title");
const turnDetail = document.querySelector("#turn-detail");
const historyList = document.querySelector("#history");
const historyEmpty = document.querySelector("#history-empty");
const scoreElements = [
  document.querySelector("#draw-score"),
  document.querySelector("#black-score"),
  document.querySelector("#white-score")
];

const styleNames = ["", "black", "white"];
const stoneNames = ["빈 교차점", "흑돌", "백돌"];
const scoreKey = "in-vibe.gomoku.scores.v1";
const scores = readScores();
const arrows = new Map([
  ["ArrowUp", [-1, 0]], ["ArrowDown", [1, 0]],
  ["ArrowLeft", [0, -1]], ["ArrowRight", [0, 1]]
]);

let mode = "computer";
let board = createBoard();
let moves = [];
let outcome = null;
let winningLine = [];
let computerTimer = null;
let focusedIndex = Math.floor(board.length / 2);

const grid = document.createElement("div");
grid.className = "intersections";
const cells = board.map((_, index) => {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "intersection";
  button.dataset.index = index;
  const stone = document.createElement("span");
  stone.className = "stone";
  stone.setAttribute("aria-hidden", "true");
  button.append(stone);
  grid.append(button);
  return { button, stone };
});
boardElement.append(grid);

function readScores() {
  const defaults = { computer: [0, 0, 0], local: [0, 0, 0] };
  try {
    const saved = JSON.parse(localStorage.getItem(scoreKey));
    for (const key of Object.keys(defaults)) {
      const values = saved?.[key];
      if (Array.isArray(values) && values.length === 3 &&
          values.every(value => Number.isSafeInteger(value) && value >= 0)) {
        defaults[key] = values;
      }
    }
  } catch {
    // The game and in-session scores are available when browser storage is blocked.
  }
  return defaults;
}

function updateScore(result, delta) {
  scores[mode][result] += delta;
  try {
    localStorage.setItem(scoreKey, JSON.stringify(scores));
  } catch {
    // Keep the current scores in memory.
  }
}

function coordinate(index) {
  const column = String.fromCharCode(65 + index % SIZE);
  const row = Math.floor(index / SIZE) + 1;
  return `${column}${row}`;
}

function nextColor() {
  return moves.length % 2 === 0 ? BLACK : WHITE;
}

function renderStatus(color, lastMove) {
  turnMarker.className = "turn-marker";
  if (outcome === EMPTY) {
    turnMarker.classList.add("draw");
    turnTitle.textContent = "무승부";
    turnDetail.textContent = "판의 모든 교차점을 채웠습니다.";
  } else if (outcome !== null) {
    turnMarker.classList.add(styleNames[outcome], "finished");
    turnTitle.textContent = `${stoneNames[outcome]} 승리!`;
    turnDetail.textContent = `${winningLine.length}목 완성 · 마지막 수 ${coordinate(lastMove.index)}`;
  } else {
    turnMarker.classList.add(styleNames[color]);
    turnTitle.textContent = computerTimer !== null ? "컴퓨터가 생각 중" : `${stoneNames[color]} 차례`;
    turnDetail.textContent = lastMove
      ? `마지막 수 ${stoneNames[lastMove.color]} ${coordinate(lastMove.index)}`
      : "빈 교차점을 선택하세요.";
  }
}

function renderHistory() {
  historyEmpty.hidden = moves.length > 0;
  const entries = moves.slice(-4).reverse().map((move, index) => {
    const entry = document.createElement("li");
    const number = document.createElement("span");
    const detail = document.createElement("span");
    number.textContent = `${moves.length - index}수`;
    detail.textContent = `${stoneNames[move.color]} ${coordinate(move.index)}`;
    entry.append(number, detail);
    return entry;
  });
  historyList.replaceChildren(...entries);
}

function render() {
  const lastMove = moves.at(-1);
  const color = nextColor();
  const locked = outcome !== null || computerTimer !== null;
  boardElement.dataset.turn = styleNames[color];
  cells.forEach(({ button, stone }, index) => {
    const empty = board[index] === EMPTY;
    const winning = winningLine.includes(index);
    button.tabIndex = index === focusedIndex ? 0 : -1;
    button.dataset.empty = empty;
    button.setAttribute("aria-disabled", String(locked || !empty));
    button.setAttribute("aria-label", `${coordinate(index)}, ${stoneNames[board[index]]}${winning ? ", 승리한 돌" : ""}`);
    button.classList.toggle("last", index === lastMove?.index);
    button.classList.toggle("winning", winning);
    stone.className = empty ? "stone" : `stone ${styleNames[board[index]]}`;
  });
  computerMode.setAttribute("aria-pressed", String(mode === "computer"));
  localMode.setAttribute("aria-pressed", String(mode === "local"));
  undoButton.disabled = moves.length === 0;
  renderStatus(color, lastMove);
  renderHistory();
  scoreElements.forEach((element, result) => {
    element.textContent = scores[mode][result];
  });
}

function place(index, color) {
  if (outcome !== null || board[index] !== EMPTY) return;

  board[index] = color;
  moves.push({ index, color });
  winningLine = findWinningLine(board, index);
  if (winningLine.length > 0) {
    outcome = color;
  } else if (moves.length === board.length) {
    outcome = EMPTY;
  }
  if (outcome !== null) {
    updateScore(outcome, 1);
  }
}

function play(index) {
  if (outcome !== null || computerTimer !== null || board[index] !== EMPTY) return;

  place(index, nextColor());
  if (mode === "computer" && outcome === null) {
    computerTimer = setTimeout(() => {
      computerTimer = null;
      place(chooseMove(board, WHITE), WHITE);
      render();
    }, 260);
  }
  render();
}

function cancelComputer() {
  if (computerTimer !== null) {
    clearTimeout(computerTimer);
    computerTimer = null;
  }
}

function reset() {
  cancelComputer();
  board = createBoard();
  moves = [];
  outcome = null;
  winningLine = [];
  focusedIndex = Math.floor(board.length / 2);
  render();
}

function undo() {
  if (moves.length === 0) return;

  cancelComputer();
  if (outcome !== null) {
    updateScore(outcome, -1);
  }
  const last = moves.pop();
  board[last.index] = EMPTY;
  if (mode === "computer" && last.color === WHITE) {
    const humanMove = moves.pop();
    board[humanMove.index] = EMPTY;
  }
  outcome = null;
  winningLine = [];
  render();
}

function selectMode(nextMode) {
  if (nextMode !== mode) {
    mode = nextMode;
    reset();
  }
}

boardElement.addEventListener("click", (event) => {
  const button = event.target.closest(".intersection");
  if (button) {
    play(Number(button.dataset.index));
  }
});

boardElement.addEventListener("focusin", (event) => {
  const button = event.target.closest(".intersection");
  if (!button) return;

  cells[focusedIndex].button.tabIndex = -1;
  focusedIndex = Number(button.dataset.index);
  button.tabIndex = 0;
});

boardElement.addEventListener("keydown", (event) => {
  const direction = arrows.get(event.key);
  if (!direction) return;
  event.preventDefault();

  const row = Math.floor(focusedIndex / SIZE) + direction[0];
  const column = focusedIndex % SIZE + direction[1];
  if (row >= 0 && row < SIZE && column >= 0 && column < SIZE) {
    cells[row * SIZE + column].button.focus();
  }
});

computerMode.addEventListener("click", () => selectMode("computer"));
localMode.addEventListener("click", () => selectMode("local"));
newGameButton.addEventListener("click", reset);
undoButton.addEventListener("click", undo);
render();
