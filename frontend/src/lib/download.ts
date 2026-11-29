/** Hands a file to the phone's downloads. */
export function saveFile(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  // The download reads the address after the click, so it is not freed at once.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
