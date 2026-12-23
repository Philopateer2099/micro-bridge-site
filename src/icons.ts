// What is printed on the pad's white keys. Our own line drawings, on a 24 by 24 grid.
const paths = {
  fast: '<path d="M13 3 5 13.5h6L10 21l8-10.5h-6L13 3Z"/>',
  approve: '<circle cx="12" cy="12" r="8.5"/><path d="m8.4 12.3 2.5 2.5 4.8-5.3"/>',
  decline: '<circle cx="12" cy="12" r="8.5"/><path d="m9.3 9.3 5.4 5.4m0-5.4-5.4 5.4"/>',
  fork: '<path d="M3.5 12H8c3.5 0 4.5-5 9.5-5M8 12c3.5 0 4.5 5 9.5 5M15 4l3 3-3 3M15 14l3 3-3 3"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
  send: '<path d="M12 19V5M6 11l6-6 6 6"/>',
};
export type Icon = keyof typeof paths;
export const icon = (name: Icon, style: string) =>
  `<svg style="${style}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</svg>`;
