// Isolated test adapter for the pinned public V3 template processor.
package main

import (
	"encoding/json"
	"os"

	"github.com/MMWOrg/mmwX-plugins/proxyparser/substore"
	"gopkg.in/yaml.v3"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	file, err := os.ReadFile(os.Args[1])
	must(err)
	var nodes []map[string]any
	must(json.NewDecoder(os.Stdin).Decode(&nodes))
	result, err := substore.NewTemplateV3Processor(nil, nil).ProcessTemplate(string(file), nodes)
	must(err)
	var config map[string]any
	must(yaml.Unmarshal([]byte(result), &config))
	must(json.NewEncoder(os.Stdout).Encode(config))
}
