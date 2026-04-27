// =============================================
//  LexAI — App JavaScript
// =============================================

// Navbar scroll effect
const navbar = document.getElementById('navbar');
window.addEventListener('scroll', () => {
  if (window.scrollY > 40) {
    navbar.classList.add('scrolled');
  } else {
    navbar.classList.remove('scrolled');
  }
});

// Mobile nav toggle
const navToggle = document.getElementById('navToggle');
const navLinks = document.querySelector('.nav-links');
navToggle.addEventListener('click', () => {
  navLinks.classList.toggle('open');
});
document.querySelectorAll('.nav-links a').forEach(link => {
  link.addEventListener('click', () => navLinks.classList.remove('open'));
});

// Scroll reveal
const revealElements = document.querySelectorAll(
  '.problem-card, .user-card, .feature-card, .step, .result-card, .tech-group, .arch-layer, .paper-card, .future-card, .team-card'
);

revealElements.forEach((el, i) => {
  el.classList.add('reveal');
  el.style.transitionDelay = `${(i % 4) * 0.08}s`;
});

const observer = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
    }
  });
}, { threshold: 0.1 });

revealElements.forEach(el => observer.observe(el));

// Animate score bar on scroll
const scoreBar = document.querySelector('.score-fill');
if (scoreBar) {
  const scoreObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        scoreBar.style.width = '68%';
        scoreObserver.disconnect();
      }
    });
  }, { threshold: 0.5 });
  scoreBar.style.width = '0';
  scoreObserver.observe(scoreBar);
}

// Animate risk bars on scroll
const riskBars = document.querySelectorAll('.risk-bar');
riskBars.forEach(bar => {
  const targetWidth = bar.style.width;
  bar.style.width = '0';
  const barObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        setTimeout(() => { bar.style.width = targetWidth; }, 100);
        barObserver.disconnect();
      }
    });
  }, { threshold: 0.5 });
  barObserver.observe(bar);
  bar.style.transition = 'width 1s ease';
});

// Smooth active nav link highlighting
const sections = document.querySelectorAll('section[id]');
const navItems = document.querySelectorAll('.nav-links a');

window.addEventListener('scroll', () => {
  let current = '';
  sections.forEach(section => {
    const top = section.offsetTop - 100;
    if (window.scrollY >= top) current = section.getAttribute('id');
  });
  navItems.forEach(a => {
    a.style.color = '';
    if (a.getAttribute('href') === '#' + current) {
      a.style.color = '#f0f4ff';
    }
  });
});
