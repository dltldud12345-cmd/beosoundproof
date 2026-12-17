# assets/vendor — 외부 라이브러리 벤더링 (2026-12-17)

CDN 장애에도 홈페이지가 그대로 동작하도록 원본 npm 배포 파일을 그대로 두었습니다(수정 없음).

| 파일 | 원본 | 버전 | 라이선스 | 쓰는 곳 |
|---|---|---|---|---|
| `img-comparison-slider.js` | https://github.com/sneas/img-comparison-slider (unpkg `img-comparison-slider@8.0.7/dist/index.js`) | 8.0.7 | MIT | `relocation.html` 같은 자리 시공 전/후 드래그 비교 |
| `scrollama.min.js` | https://github.com/russellsamora/scrollama (unpkg `scrollama@3.2.0/build/scrollama.min.js`) | 3.2.0 | MIT | `index.html` `#home-process` 부스 제작과정 스크롤 스토리 |
| `html2pdf.bundle.min.js` | https://github.com/eKoopmans/html2pdf.js (unpkg `html2pdf.js@0.14.0/dist/html2pdf.bundle.min.js`) | 0.14.0 | MIT | `quote.html` 빠른 견적 PDF 저장 — **버튼 클릭 시에만** 동적 로드 |

- `html2pdf.bundle.min.js`에는 html2canvas·jsPDF가 함께 들어 있습니다(둘 다 MIT).
- 각 파일의 sha256:
  - `img-comparison-slider.js` `6e01335000bbafdd053f851db4e0025dc3e0fadd677deca51548d6fe95b42162`
  - `scrollama.min.js` `17d8c6db877708006d0f22a42d030b192fa68a721292253ce70a7d85301e7433`
  - `html2pdf.bundle.min.js` `9563c45f032179c73454293a649929e60fc24c05a326e8ab2811cfa8f25c3607`
