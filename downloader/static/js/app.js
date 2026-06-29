document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('metadata-form');
  const urlInput = document.getElementById('video-url');
  const resultCard = document.getElementById('result-card');
  const loadingState = document.getElementById('loading-state');
  const toast = new bootstrap.Toast(document.getElementById('toast'));
  const toastBody = document.getElementById('toast-body');
  const thumbnail = document.getElementById('thumbnail');
  const title = document.getElementById('video-title');
  const duration = document.getElementById('duration');
  const channel = document.getElementById('channel');
  const uploadDate = document.getElementById('upload-date');
  const videoQualities = document.getElementById('video-qualities');
  const progressRing = document.getElementById('download-progress');
  const progressCircle = document.getElementById('progress-circle');
  const progressText = document.getElementById('progress-text');
  let progressTimer = null;

  const showToast = (message, isError = false) => {
    toastBody.textContent = message;
    toast._element.classList.remove('text-bg-danger', 'text-bg-success');
    toast._element.classList.add(isError ? 'text-bg-danger' : 'text-bg-success');
    toast.show();
  };

  const setLoading = (isLoading) => {
    loadingState.classList.toggle('d-none', !isLoading);
    form.querySelector('button').disabled = isLoading;
  };

  const updateProgress = (percent) => {
    const radius = 20;
    const circumference = 2 * Math.PI * radius;
    progressCircle.style.strokeDasharray = circumference;
    progressCircle.style.strokeDashoffset = circumference * (1 - percent / 100);
    progressText.textContent = `${Math.round(percent)}%`;
  };

  const showDownloadProgress = () => {
    progressRing.classList.remove('d-none');
    updateProgress(0);
    if (progressTimer) clearInterval(progressTimer);
    let percent = 0;
    progressTimer = setInterval(() => {
      percent = Math.min(percent + 8, 92);
      updateProgress(percent);
      if (percent >= 92) clearInterval(progressTimer);
    }, 180);
  };

  const hideDownloadProgress = () => {
    if (progressTimer) clearInterval(progressTimer);
    progressTimer = null;
    progressRing.classList.add('d-none');
  };

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const url = urlInput.value.trim();
    if (!url) {
      showToast('Please paste a valid YouTube URL.', true);
      return;
    }

    setLoading(true);
    try {
      const response = await fetch('/metadata/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
        },
        body: JSON.stringify({ url }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Unable to analyze the video.');
      }

      thumbnail.src = data.thumbnail || '';
      title.textContent = data.title;
      duration.textContent = data.duration;
      channel.textContent = data.channel;
      uploadDate.textContent = data.upload_date;
      resultCard.classList.remove('d-none');

      videoQualities.innerHTML = '';
      data.qualities.forEach((quality) => {
        const button = document.createElement('button');
        button.className = 'quality-btn btn';
        button.textContent = quality.label;
        button.addEventListener('click', () => {
          document.querySelectorAll('.quality-btn').forEach((item) => item.classList.remove('active'));
          button.classList.add('active');
          downloadMedia(url, quality.id, data.title, button);
        });
        videoQualities.appendChild(button);
      });

      showToast('Preview ready. Choose a download option.');
    } catch (error) {
      showToast(error.message, true);
    } finally {
      setLoading(false);
    }
  });

  const downloadMedia = async (url, quality, title, button) => {
    showDownloadProgress();
    button.disabled = true;
    try {
      const response = await fetch('/download/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
        },
        body: JSON.stringify({ url, kind: 'video', quality, title }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || 'Download failed.');
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = `${title}.mp4`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);
      updateProgress(100);
      showToast('Download started.');
    } catch (error) {
      hideDownloadProgress();
      showToast(error.message, true);
    } finally {
      button.disabled = false;
      setTimeout(hideDownloadProgress, 300);
    }
  };
});
