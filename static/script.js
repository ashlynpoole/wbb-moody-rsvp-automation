// Wait for the webpage to fully load before attaching click handlers
document.addEventListener('DOMContentLoaded', function () {
  // Locate every single RSVP checkbox on the screen
  var checkboxes = document.querySelectorAll('.rsvp-checkbox');

  checkboxes.forEach(function (checkbox) {
    // Watch for whenever an athlete clicks a checkbox card
    checkbox.addEventListener('change', function () {
      var index = this.getAttribute('data-index');
      var label = document.getElementById('label_' + index);
      var statusText = document.getElementById('text_' + index);

      if (this.checked) {
        label.style.backgroundColor = '#1abc9c';
        label.style.color = '#ffffff';
        statusText.innerText = '✓ Going!';
      } else {
        label.style.backgroundColor = '#e8f8f5';
        label.style.color = '#1abc9c';
        statusText.innerText = 'Going?';
      }
    });
  });
});
