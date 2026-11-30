const refresh = document.querySelector("#refresh-seats");
const status = document.querySelector("#seat-status");
const panel = document.querySelector("[data-seat-url]");
const book = document.querySelector("#book-seat");

refresh.hidden = false;
refresh.addEventListener("click", async () => {
  refresh.disabled = true;
  status.textContent = "좌석 현황을 확인하고 있습니다.";
  try {
    const response = await fetch(panel.dataset.seatUrl, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(7000),
    });
    if (!response.ok) throw new Error("availability");
    const result = await response.json();
    const notice = result.registration_open ? "" : "운영자가 접수를 종료했습니다. ";
    status.textContent = `${notice}남은 좌석 ${result.remaining} / 정원 ${result.capacity}`;
    if (book) {
      book.disabled = !result.registration_open || result.remaining === 0;
      book.textContent = book.disabled ? "신청 마감" : "세미나 신청";
    }
  } catch {
    status.textContent = "현황을 가져오지 못했습니다. 다시 시도해 주세요.";
  } finally {
    refresh.disabled = false;
  }
});
