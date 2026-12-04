import React, { useEffect, useRef } from 'react';

const InteractiveMedicalBg = () => {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    let animationFrameId;

    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener('resize', resize);

    const mouse = { x: null, y: null, radius: 180 };
    const handleMouseMove = (e) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
    };
    const handleMouseLeave = () => {
      mouse.x = null;
      mouse.y = null;
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseleave', handleMouseLeave);

    // Floating medical symbols & molecular nodes
    const symbolTypes = ['cross', 'hexagon', 'pulse', 'node', 'cross', 'node'];
    const itemCount = Math.min(48, Math.floor((window.innerWidth * window.innerHeight) / 26000));

    const items = Array.from({ length: itemCount }, (_, i) => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.45,
      vy: (Math.random() - 0.5) * 0.45,
      size: Math.random() * 7 + 7,
      rotation: Math.random() * Math.PI * 2,
      vRot: (Math.random() - 0.5) * 0.008,
      type: symbolTypes[i % symbolTypes.length],
      pulse: Math.random() * Math.PI * 2,
    }));

    let time = 0;

    // 1. Draw subtle clinical telemetry grid
    const drawClinicalGrid = () => {
      const gridSize = 48;
      ctx.strokeStyle = 'rgba(251, 191, 36, 0.035)';
      ctx.lineWidth = 1;

      for (let x = 0; x < canvas.width; x += gridSize) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
        ctx.stroke();
      }
      for (let y = 0; y < canvas.height; y += gridSize) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
        ctx.stroke();
      }
    };

    // 2. Draw vertical rotating DNA Double Helix on the left side
    const drawDNAHelix = () => {
      const centerX = Math.max(90, canvas.width * 0.09);
      const amplitude = 36;
      const frequency = 0.022;
      const step = 18;

      for (let y = -20; y < canvas.height + 20; y += step) {
        const angle = y * frequency + time * 1.4;
        const x1 = centerX + Math.sin(angle) * amplitude;
        const x2 = centerX + Math.sin(angle + Math.PI) * amplitude;
        const depth = Math.cos(angle);

        // Base-pair rung
        ctx.beginPath();
        ctx.strokeStyle = `rgba(251, 191, 36, ${0.08 + Math.abs(depth) * 0.08})`;
        ctx.lineWidth = 1.2;
        ctx.moveTo(x1, y);
        ctx.lineTo(x2, y);
        ctx.stroke();

        // Strand A nucleotide (Gold)
        ctx.beginPath();
        ctx.arc(x1, y, depth > 0 ? 3.2 : 2, 0, Math.PI * 2);
        ctx.fillStyle = depth > 0 ? 'rgba(251, 191, 36, 0.42)' : 'rgba(251, 191, 36, 0.16)';
        ctx.fill();

        // Strand B nucleotide (Medical Teal)
        ctx.beginPath();
        ctx.arc(x2, y, depth < 0 ? 3.2 : 2, 0, Math.PI * 2);
        ctx.fillStyle = depth < 0 ? 'rgba(45, 212, 191, 0.42)' : 'rgba(45, 212, 191, 0.16)';
        ctx.fill();
      }
    };

    // 3. Draw live ECG heartbeat waveform with glowing scanner head
    const drawLiveECG = () => {
      const midY = canvas.height * 0.52;
      const scanX = (time * 130) % (canvas.width + 120);

      const getECGY = (x) => {
        const phase = x % 340;
        if (phase > 120 && phase < 138) return -10 * Math.sin(((phase - 120) / 18) * Math.PI); // P wave
        if (phase >= 150 && phase < 158) return 14; // Q dip
        if (phase >= 158 && phase < 168) return -62; // R peak
        if (phase >= 168 && phase < 178) return 26; // S dip
        if (phase >= 205 && phase < 238) return -15 * Math.sin(((phase - 205) / 33) * Math.PI); // T wave
        return 0;
      };

      ctx.beginPath();
      ctx.strokeStyle = 'rgba(251, 191, 36, 0.13)';
      ctx.lineWidth = 1.6;
      for (let x = 0; x < canvas.width; x += 3) {
        const y = midY + getECGY(x);
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();

      // Glowing heartbeat tracker dot moving along the ECG line
      if (scanX >= 0 && scanX <= canvas.width) {
        const dotY = midY + getECGY(scanX);
        const glow = ctx.createRadialGradient(scanX, dotY, 1, scanX, dotY, 18);
        glow.addColorStop(0, 'rgba(251, 191, 36, 0.9)');
        glow.addColorStop(0.4, 'rgba(45, 212, 191, 0.35)');
        glow.addColorStop(1, 'rgba(251, 191, 36, 0)');

        ctx.fillStyle = glow;
        ctx.beginPath();
        ctx.arc(scanX, dotY, 18, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = '#fde68a';
        ctx.beginPath();
        ctx.arc(scanX, dotY, 3, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    // 4. Draw individual medical icons (Medical Cross, Benzene/Molecular Ring, Pulse)
    const drawMedicalSymbol = (item, isHighlighted) => {
      ctx.save();
      ctx.translate(item.x, item.y);
      ctx.rotate(item.rotation);

      const alpha = isHighlighted ? 0.65 : 0.22;
      const strokeColor = isHighlighted
        ? 'rgba(45, 212, 191, 0.75)'
        : 'rgba(251, 191, 36, 0.32)';

      ctx.strokeStyle = strokeColor;
      ctx.fillStyle = `rgba(251, 191, 36, ${alpha * 0.35})`;
      ctx.lineWidth = isHighlighted ? 1.6 : 1.1;

      const s = item.size;

      if (item.type === 'cross') {
        // Medical Plus / Cross
        const w = s * 0.36;
        ctx.beginPath();
        ctx.moveTo(-w, -s);
        ctx.lineTo(w, -s);
        ctx.lineTo(w, -w);
        ctx.lineTo(s, -w);
        ctx.lineTo(s, w);
        ctx.lineTo(w, w);
        ctx.lineTo(w, s);
        ctx.lineTo(-w, s);
        ctx.lineTo(-w, w);
        ctx.lineTo(-s, w);
        ctx.lineTo(-s, -w);
        ctx.lineTo(-w, -w);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else if (item.type === 'hexagon') {
        // Pharmaceutical / Molecular Ring
        ctx.beginPath();
        for (let i = 0; i < 6; i++) {
          const a = (Math.PI / 3) * i;
          const px = Math.cos(a) * s;
          const py = Math.sin(a) * s;
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.closePath();
        ctx.stroke();

        // Inner ring
        ctx.beginPath();
        ctx.arc(0, 0, s * 0.45, 0, Math.PI * 2);
        ctx.stroke();
      } else if (item.type === 'pulse') {
        // Mini heartbeat wave icon
        ctx.beginPath();
        ctx.moveTo(-s * 1.2, 0);
        ctx.lineTo(-s * 0.5, 0);
        ctx.lineTo(-s * 0.2, -s * 0.8);
        ctx.lineTo(s * 0.2, s * 0.8);
        ctx.lineTo(s * 0.5, 0);
        ctx.lineTo(s * 1.2, 0);
        ctx.stroke();
      } else {
        // Glowing diagnostic cell/node
        ctx.beginPath();
        ctx.arc(0, 0, s * 0.35, 0, Math.PI * 2);
        ctx.fillStyle = isHighlighted ? 'rgba(45, 212, 191, 0.85)' : 'rgba(251, 191, 36, 0.45)';
        ctx.fill();
      }

      ctx.restore();
    };

    const animate = () => {
      time += 0.016;
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Deep obsidian radial backdrop
      const grad = ctx.createRadialGradient(
        canvas.width * 0.5,
        canvas.height * 0.25,
        80,
        canvas.width * 0.5,
        canvas.height * 0.5,
        canvas.width * 0.9
      );
      grad.addColorStop(0, 'rgba(30, 41, 59, 0.45)');
      grad.addColorStop(0.55, 'rgba(9, 13, 22, 0.88)');
      grad.addColorStop(1, '#020617');
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      drawClinicalGrid();
      drawDNAHelix();
      drawLiveECG();

      // Update & draw floating medical elements
      items.forEach((item, i) => {
        item.x += item.vx;
        item.y += item.vy;
        item.rotation += item.vRot;

        if (item.x < -20) item.x = canvas.width + 20;
        if (item.x > canvas.width + 20) item.x = -20;
        if (item.y < -20) item.y = canvas.height + 20;
        if (item.y > canvas.height + 20) item.y = -20;

        let isHighlighted = false;

        // Cursor telemetry interaction
        if (mouse.x !== null && mouse.y !== null) {
          const dx = mouse.x - item.x;
          const dy = mouse.y - item.y;
          const dist = Math.hypot(dx, dy);

          if (dist < mouse.radius) {
            isHighlighted = true;
            ctx.beginPath();
            ctx.strokeStyle = `rgba(45, 212, 191, ${(1 - dist / mouse.radius) * 0.5})`;
            ctx.lineWidth = 1.1;
            ctx.moveTo(item.x, item.y);
            ctx.lineTo(mouse.x, mouse.y);
            ctx.stroke();

            // Gentle magnetic pull toward cursor
            item.x += dx * 0.004;
            item.y += dy * 0.004;
          }
        }

        // Connect nearby medical nodes with subtle gold synapses
        for (let j = i + 1; j < items.length; j++) {
          const other = items[j];
          const dist = Math.hypot(item.x - other.x, item.y - other.y);
          if (dist < 145) {
            ctx.beginPath();
            ctx.strokeStyle = `rgba(251, 191, 36, ${(1 - dist / 145) * 0.14})`;
            ctx.lineWidth = 0.8;
            ctx.moveTo(item.x, item.y);
            ctx.lineTo(other.x, other.y);
            ctx.stroke();
          }
        }

        drawMedicalSymbol(item, isHighlighted);
      });

      animationFrameId = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      cancelAnimationFrame(animationFrameId);
      window.removeEventListener('resize', resize);
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseleave', handleMouseLeave);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        zIndex: 0,
        pointerEvents: 'none',
      }}
    />
  );
};

export default InteractiveMedicalBg;