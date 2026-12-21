package cutoutqa

import (
	"image"
	"image/color"
	"image/jpeg"
	"image/png"
	"os"
	"path/filepath"
	"testing"
)

func savePNG(t *testing.T, path string, im image.Image) {
	t.Helper()
	f, err := os.Create(path)
	if err != nil {
		t.Fatalf("create %s: %v", path, err)
	}
	defer f.Close()
	if err := png.Encode(f, im); err != nil {
		t.Fatalf("encode png: %v", err)
	}
}

func saveJPEG(t *testing.T, path string, im image.Image) {
	t.Helper()
	f, err := os.Create(path)
	if err != nil {
		t.Fatalf("create %s: %v", path, err)
	}
	defer f.Close()
	if err := jpeg.Encode(f, im, &jpeg.Options{Quality: 95}); err != nil {
		t.Fatalf("encode jpeg: %v", err)
	}
}

func TestAuditAmazonPassAndFail(t *testing.T) {
	dir := t.TempDir()

	// Compliant 2000x2000 pure white with 88% height subject
	passImg := image.NewRGBA(image.Rect(0, 0, 2000, 2000))
	for y := 0; y < 2000; y++ {
		for x := 0; x < 2000; x++ {
			c := color.RGBA{255, 255, 255, 255}
			if x >= 300 && x <= 1700 && y >= 120 && y <= 1880 {
				c = color.RGBA{40, 75, 130, 255}
			}
			passImg.SetRGBA(x, y, c)
		}
	}
	passPath := filepath.Join(dir, "mug_pass.png")
	savePNG(t, passPath, passImg)

	res, err := AuditAmazon(passPath, DefaultAmazonOptions())
	if err != nil {
		t.Fatalf("AuditAmazon pass error: %v", err)
	}
	if !res.Passed || res.BorderPureWhitePct != 100.0 || res.SubjectFillPct < 85.0 {
		t.Fatalf("expected Amazon pass, got %+v", res)
	}

	// Failing off-white RGB(252,252,252) & 50% fill
	failImg := image.NewRGBA(image.Rect(0, 0, 1600, 1600))
	for y := 0; y < 1600; y++ {
		for x := 0; x < 1600; x++ {
			c := color.RGBA{252, 252, 252, 255}
			if x >= 400 && x <= 1200 && y >= 400 && y <= 1200 {
				c = color.RGBA{30, 30, 30, 255}
			}
			failImg.SetRGBA(x, y, c)
		}
	}
	failPath := filepath.Join(dir, "bottle_fail.jpg")
	saveJPEG(t, failPath, failImg)

	resFail, err := AuditAmazon(failPath, DefaultAmazonOptions())
	if err != nil {
		t.Fatalf("AuditAmazon fail error: %v", err)
	}
	if resFail.Passed || resFail.BorderPureWhitePct >= 50.0 || resFail.SubjectFillPct >= 85.0 {
		t.Fatalf("expected Amazon fail, got %+v", resFail)
	}
}

func TestAuditAlphaFakeVsReal(t *testing.T) {
	dir := t.TempDir()

	fake := image.NewNRGBA(image.Rect(0, 0, 200, 200))
	for y := 0; y < 200; y++ {
		for x := 0; x < 200; x++ {
			fake.SetNRGBA(x, y, color.NRGBA{240, 240, 240, 255})
		}
	}
	fakePath := filepath.Join(dir, "fake.png")
	savePNG(t, fakePath, fake)
	fakeRes, err := AuditAlpha(fakePath)
	if err != nil {
		t.Fatalf("AuditAlpha fake err: %v", err)
	}
	if fakeRes.Passed || fakeRes.TransparentPct != 0 {
		t.Fatalf("expected fake alpha fail, got %+v", fakeRes)
	}

	real := image.NewNRGBA(image.Rect(0, 0, 200, 200))
	for y := 40; y < 160; y++ {
		for x := 40; x < 160; x++ {
			a := uint8(255)
			if x == 40 || x == 159 || y == 40 || y == 159 {
				a = 128
			}
			real.SetNRGBA(x, y, color.NRGBA{20, 120, 200, a})
		}
	}
	realPath := filepath.Join(dir, "real.png")
	savePNG(t, realPath, real)
	realRes, err := AuditAlpha(realPath)
	if err != nil {
		t.Fatalf("AuditAlpha real err: %v", err)
	}
	if !realRes.Passed || realRes.TransparentPct < 50 || realRes.SemiTransparentEdgePct <= 0 {
		t.Fatalf("expected real alpha pass, got %+v", realRes)
	}
}

func TestAuditPassportWhiteLightBlueAndShadow(t *testing.T) {
	dir := t.TempDir()

	// Light blue pass
	lb := image.NewRGBA(image.Rect(0, 0, 600, 600))
	for y := 0; y < 600; y++ {
		for x := 0; x < 600; x++ {
			lb.SetRGBA(x, y, color.RGBA{186, 230, 253, 255})
		}
	}
	lbPath := filepath.Join(dir, "lightblue.png")
	savePNG(t, lbPath, lb)

	opts := DefaultPassportOptions()
	opts.Preset = "lightblue_id"
	resLB, err := AuditPassport(lbPath, opts)
	if err != nil {
		t.Fatalf("AuditPassport lb err: %v", err)
	}
	if !resLB.Passed || resLB.ColorDelta != 0 {
		t.Fatalf("expected lightblue pass, got %+v", resLB)
	}

	// Shadow gradient wall fail
	shadow := image.NewRGBA(image.Rect(0, 0, 600, 600))
	for y := 0; y < 600; y++ {
		for x := 0; x < 600; x++ {
			v := uint8(250 - (x * 90 / 600))
			shadow.SetRGBA(x, y, color.RGBA{v, v - 5, v - 10, 255})
		}
	}
	shadowPath := filepath.Join(dir, "shadow.jpg")
	saveJPEG(t, shadowPath, shadow)

	resShadow, err := AuditPassport(shadowPath, DefaultPassportOptions())
	if err != nil {
		t.Fatalf("AuditPassport shadow err: %v", err)
	}
	if resShadow.Passed || resShadow.BGStdDev <= 10.0 {
		t.Fatalf("expected shadow fail, got %+v", resShadow)
	}
}
