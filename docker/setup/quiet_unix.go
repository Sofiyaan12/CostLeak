//go:build !windows

package main

import "os/exec"

func quiet(cmd *exec.Cmd) {}
