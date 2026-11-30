export const SIZE = 15;
export const EMPTY = 0;
export const BLACK = 1;
export const WHITE = 2;

const DIRECTIONS = [[1, 0], [0, 1], [1, 1], [1, -1]];
const MIDDLE = Math.floor(SIZE / 2);
const WIN = 100_000;
const FORK = 12_000;
const BUILD_POINTS = [0, 0, 12, 75];

function inside(row, column) {
  return row >= 0 && row < SIZE && column >= 0 && column < SIZE;
}

export function createBoard() {
  return Array(SIZE * SIZE).fill(EMPTY);
}

export function findWinningLine(board, index) {
  const color = board[index];
  if (color !== BLACK && color !== WHITE) return [];

  const row = Math.floor(index / SIZE);
  const column = index % SIZE;

  for (const [rowStep, columnStep] of DIRECTIONS) {
    const line = [index];
    for (const sign of [-1, 1]) {
      for (let distance = 1; distance < SIZE; distance++) {
        const nextRow = row + distance * rowStep * sign;
        const nextColumn = column + distance * columnStep * sign;
        const next = nextRow * SIZE + nextColumn;
        if (!inside(nextRow, nextColumn) || board[next] !== color) break;

        if (sign < 0) line.unshift(next);
        else line.push(next);
      }
    }
    if (line.length >= 5) return line;
  }
  return [];
}

function getCandidates(board) {
  const candidates = new Set();
  board.forEach((stone, index) => {
    if (stone === EMPTY) return;
    const row = Math.floor(index / SIZE);
    const column = index % SIZE;

    for (let nextRow = row - 2; nextRow <= row + 2; nextRow++) {
      for (let nextColumn = column - 2; nextColumn <= column + 2; nextColumn++) {
        const next = nextRow * SIZE + nextColumn;
        if (inside(nextRow, nextColumn) && board[next] === EMPTY) {
          candidates.add(next);
        }
      }
    }
  });
  return candidates;
}

function scoreMove(board, index, color) {
  const row = Math.floor(index / SIZE);
  const column = index % SIZE;
  const finishSquares = new Set();
  let patternScore = 0;
  let threeDirections = 0;

  for (const [rowStep, columnStep] of DIRECTIONS) {
    let bestBuild = 0;

    // Examine every possible five-cell line that includes the proposed move.
    for (let start = -4; start <= 0; start++) {
      let stones = 0;
      let remaining = -1;
      let blocked = false;
      for (let offset = start; offset < start + 5; offset++) {
        const nextRow = row + offset * rowStep;
        const nextColumn = column + offset * columnStep;
        const next = nextRow * SIZE + nextColumn;
        if (!inside(nextRow, nextColumn) || (board[next] !== EMPTY && board[next] !== color)) {
          blocked = true;
          break;
        }
        if (offset === 0 || board[next] === color) stones++;
        else remaining = next;
      }
      if (blocked) continue;
      if (stones === 5) return WIN;
      if (stones === 4) finishSquares.add(remaining);
      else bestBuild = Math.max(bestBuild, BUILD_POINTS[stones]);
    }

    patternScore += bestBuild;
    if (bestBuild === BUILD_POINTS[3]) threeDirections++;
  }

  // Two separate winning squares cannot both be blocked in one reply.
  if (finishSquares.size >= 2) return FORK + patternScore;
  if (finishSquares.size === 1) return 1_800 + patternScore;
  if (threeDirections >= 2) patternScore += 240;
  return patternScore;
}

export function chooseMove(board, color) {
  const candidates = getCandidates(board);
  if (candidates.size === 0) {
    const center = MIDDLE * SIZE + MIDDLE;
    return board[center] === EMPTY ? center : -1;
  }

  const opponent = color === BLACK ? WHITE : BLACK;
  let bestScore = -Infinity;
  let bestMove = -1;

  for (const index of candidates) {
    const attack = scoreMove(board, index, color);
    if (attack === WIN) return index;

    const defense = scoreMove(board, index, opponent);
    const row = Math.floor(index / SIZE);
    const column = index % SIZE;
    const distanceFromCenter = Math.abs(row - MIDDLE) + Math.abs(column - MIDDLE);
    const attackWeight = attack >= FORK ? 1.25 : 1;
    const score = attack * attackWeight + defense * 1.1 - distanceFromCenter / SIZE;
    if (score > bestScore) {
      bestScore = score;
      bestMove = index;
    }
  }
  return bestMove;
}
